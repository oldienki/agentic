#!/usr/bin/env python3
"""Fun-CosyVoice3-0.5B (audio.cpp GGML Q8_0, 24 kHz CPU) Deep Dive TTS runner."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any

# Allow importing common.py both inside the container (/opt/deepdive) and on host (tests)
_RUNNER_DIR = Path(__file__).resolve().parent
for _cand in ("/opt/deepdive", str(_RUNNER_DIR.parent.parent)):
    if Path(_cand).is_dir() and _cand not in sys.path:
        sys.path.insert(0, _cand)
import common  # pylint: disable=import-error,wrong-import-position

ENGINE_NAME = "cosyvoice"
ENGINE_VERSION = "3.0.0-audiocpp-q8"
MODEL_REL_PATH = "audio-cpp/cosyvoice3-q8_0.gguf"
MODEL_MIN_BYTES = 1_500_000_000
MODEL_URL = (
    "https://huggingface.co/audio-cpp/audio.cpp-gguf/resolve/main/"
    "CosyVoice3-GGUF/cosyvoice3-q8_0.gguf"
)
SAMPLE_RATE = 24000
DEFAULT_SEED = 1986

DEFAULT_MODELS_ROOT = Path(os.environ.get("DEEPDIVE_MODELS_DIR", "/opt/deepdive/models-cache"))
DEFAULT_VOICES_DIR = Path(
    os.environ.get(
        "DEEPDIVE_COSYVOICE_VOICES_DIR",
        "/opt/deepdive/voices" if Path("/opt/deepdive/voices").is_dir() else str(_RUNNER_DIR / "voices"),
    )
)
DEFAULT_AUDIOCPP_CLI = Path(os.environ.get("AUDIOCPP_CLI", "/opt/audiocpp/audiocpp_cli"))


def load_voice_catalog(voices_dir: Path = DEFAULT_VOICES_DIR) -> dict[str, dict[str, Any]]:
    catalog_path = voices_dir / "voices.json"
    if not catalog_path.is_file():
        return {}
    data = json.loads(catalog_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid CosyVoice catalog: {catalog_path}")
    return data


def resolve_voice_reference(
    voice_id: str,
    *,
    repo_root: Path,
    voices_dir: Path = DEFAULT_VOICES_DIR,
) -> tuple[str, Path, str]:
    """Resolve a voice spec into (cache_spk_id, audio_path, prompt_text).

    Supports:
    - Built-in curated voice IDs from voices.json (e.g. 'ru_sofia', 'ru_filip')
    - Custom repo-relative reference clips:
      'ref:docs/deepdives/voices/host.wav' (cross-lingual mode, empty prompt_text)
      'ref:docs/deepdives/voices/host.wav|Reference transcript text' (zero-shot mode)
    """
    raw = voice_id.strip()
    if not raw:
        raise ValueError("CosyVoice voice ID cannot be empty")

    if raw.startswith("ref:"):
        payload = raw[4:]
        if "|" in payload:
            rel_path, prompt_text = payload.split("|", 1)
        else:
            rel_path, prompt_text = payload, ""
        rel_path = rel_path.strip()
        if not rel_path:
            raise ValueError(f"Empty reference path in voice '{voice_id}'")
        resolved = (repo_root / rel_path).resolve()
        if not common.is_within_roots(resolved, [repo_root]):
            raise ValueError(f"Voice reference path escapes repository root: '{rel_path}'")
        if not resolved.is_file():
            raise FileNotFoundError(f"Voice reference audio not found: {resolved}")
        return f"custom:{rel_path}", resolved, prompt_text.strip()

    catalog = load_voice_catalog(voices_dir)
    key = raw.lower()
    if key not in catalog:
        avail = ", ".join(sorted(catalog)) or "(none)"
        raise ValueError(
            f"CosyVoice voice '{voice_id}' not found. "
            f"Available built-ins: {avail} (or use 'ref:<repo-relative-audio>[|<transcript>]')"
        )
    entry = catalog[key]
    ref_path = (voices_dir / str(entry["file"])).resolve()
    if not common.is_within_roots(ref_path, [voices_dir]):
        raise ValueError(f"Catalog voice path escapes voices directory: {entry['file']}")
    if not ref_path.is_file():
        raise FileNotFoundError(f"Built-in voice reference file missing: {ref_path}")
    return key, ref_path, str(entry.get("prompt_text") or "").strip()


def ensure_model_file(models_root: Path = DEFAULT_MODELS_ROOT) -> Path:
    """Ensure cosyvoice3-q8_0.gguf exists in the persistent host models cache."""
    dst = (models_root / MODEL_REL_PATH).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_file() and dst.stat().st_size >= MODEL_MIN_BYTES:
        return dst

    lock_path = dst.parent / ".cosyvoice3-q8_0.gguf.lock"
    with lock_path.open("w", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        try:
            if dst.is_file() and dst.stat().st_size >= MODEL_MIN_BYTES:
                return dst
            part = dst.with_name(dst.name + ".part")
            print(f"[cosyvoice] Downloading {MODEL_REL_PATH} (~2.1 GiB)...", flush=True)
            res = subprocess.run(
                ["curl", "-fL", "--retry", "3", "-C", "-", MODEL_URL, "-o", str(part)],
                check=False,
            )
            if res.returncode != 0 or not part.is_file() or part.stat().st_size < MODEL_MIN_BYTES:
                raise RuntimeError(
                    f"Failed to download {MODEL_URL} into {dst} "
                    "(check network connectivity or pre-populate ~/.cache/deepdive/models)"
                )
            os.replace(part, dst)
        finally:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
    return dst


def _available_ram_gb() -> float:
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemAvailable:"):
                kb = int(line.split()[1])
                return kb / (1024.0 * 1024.0)
    except OSError:
        pass
    return 0.0


def choose_worker_count(uncached_turns: int) -> int:
    """Choose parallel audiocpp_cli workers (default 2 on >=16-core, >=12 GiB hosts when >=4 turns)."""
    env_val = os.environ.get("COSYVOICE_WORKERS", "").strip()
    if env_val:
        try:
            return max(1, min(int(env_val), max(1, uncached_turns)))
        except ValueError as exc:
            raise ValueError(f"Invalid COSYVOICE_WORKERS='{env_val}'") from exc
    if uncached_turns < 4:
        return 1
    cpus = os.cpu_count() or 1
    if cpus >= 16 and _available_ram_gb() >= 12.0:
        return 2
    return 1


def choose_threads_per_worker(workers: int) -> int:
    env_val = os.environ.get("COSYVOICE_THREADS", "").strip()
    if env_val:
        try:
            return max(1, int(env_val))
        except ValueError as exc:
            raise ValueError(f"Invalid COSYVOICE_THREADS='{env_val}'") from exc
    cpus = os.cpu_count() or 4
    physical = max(1, cpus // 2) if cpus >= 16 else cpus
    return max(1, min(12, physical // max(1, workers)))


def _decode_reference_to_wav(src_audio: Path, tmp_dir: Path, cache: dict[Path, Path]) -> Path:
    if src_audio in cache and cache[src_audio].is_file():
        return cache[src_audio]
    dst_wav = tmp_dir / f"ref_{len(cache)}_{src_audio.stem}.wav"
    res = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(src_audio),
            "-ac",
            "1",
            "-ar",
            str(SAMPLE_RATE),
            "-c:a",
            "pcm_s16le",
            str(dst_wav),
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    if res.returncode != 0 or not dst_wav.is_file():
        raise RuntimeError(f"ffmpeg failed decoding reference '{src_audio}': {res.stderr.strip()}")
    cache[src_audio] = dst_wav
    return dst_wav


def _build_audiocpp_cmd(
    *,
    cli_bin: Path,
    model_path: Path,
    req_file: Path,
    out_dir: Path,
    threads: int,
    backend_impl: str | None = None,
) -> list[str]:
    cmd = [
        str(cli_bin),
        "--task",
        "clon",
        "--family",
        "cosyvoice3",
        "--model",
        str(model_path),
        "--backend",
        "cpu",
        "--threads",
        str(threads),
        "--session-option",
        "cosyvoice3.reference_cache_slots=4",
        "--session-option",
        "cosyvoice3.conv1d_direct=auto",
        "--request-sequence",
        str(req_file),
        "--out-dir",
        str(out_dir),
        "--metrics",
    ]
    impl = backend_impl if backend_impl is not None else os.environ.get("AUDIOCPP_BACKEND_IMPL", "optimized_v1").strip()
    if impl and impl.lower() != "default":
        cmd.extend(["--backend-impl", impl])
    return cmd


def _build_request_entry(
    *,
    req_id: str,
    text: str,
    voice: common.VoiceSpec,
    ref_wav: Path,
    prompt_text: str,
) -> dict[str, Any]:
    opts: dict[str, Any] = {
        "template_name": "zero_shot" if prompt_text else "cross_lingual",
    }
    if abs(voice.speed - 1.0) > 0.01:
        opts["speed"] = max(0.5, min(2.0, float(voice.speed)))
    flow_steps = os.environ.get("COSYVOICE_FLOW_STEPS", "").strip()
    if flow_steps:
        opts["num_inference_steps"] = max(1, int(flow_steps))

    entry: dict[str, Any] = {
        "id": req_id,
        "text": text,
        "voice_ref": str(ref_wav),
        "seed": DEFAULT_SEED,
        "options": opts,
    }
    if prompt_text:
        entry["reference_text"] = prompt_text
    return entry


def _run_audiocpp_batch(
    tasks: list[dict[str, Any]],
    *,
    repo_root: Path,
    model_path: Path,
    tts_cache: Path,
    cli_bin: Path = DEFAULT_AUDIOCPP_CLI,
    voices_dir: Path = DEFAULT_VOICES_DIR,
) -> None:
    if not tasks:
        return
    if not cli_bin.is_file():
        raise RuntimeError(f"audiocpp_cli binary not found: {cli_bin}")

    workers = choose_worker_count(len(tasks))
    threads = choose_threads_per_worker(workers)
    print(
        f"[cosyvoice] Synthesizing {len(tasks)} uncached turn(s) via audio.cpp Q8_0 "
        f"({workers} worker(s) x {threads} threads)...",
        flush=True,
    )

    with tempfile.TemporaryDirectory(prefix="dd-audiocpp-") as tmp_root_str:
        tmp_root = Path(tmp_root_str)
        refs_tmp = tmp_root / "refs"
        refs_tmp.mkdir(parents=True, exist_ok=True)
        decoded_refs: dict[Path, Path] = {}

        # Round-robin balance by text length (longest first)
        ordered = sorted(tasks, key=lambda t: len(t["text"]), reverse=True)
        shards: list[list[dict[str, Any]]] = [[] for _ in range(workers)]
        for idx, task in enumerate(ordered):
            shards[idx % workers].append(task)

        procs: list[tuple[int, subprocess.Popen[str], Path, list[dict[str, Any]]]] = []
        for w_idx, shard in enumerate(shards, start=1):
            if not shard:
                continue
            w_dir = tmp_root / f"worker_{w_idx}"
            w_out = w_dir / "out"
            w_out.mkdir(parents=True, exist_ok=True)

            requests_payload: list[dict[str, Any]] = []
            for task in shard:
                voice: common.VoiceSpec = task["voice_spec"]
                _spk_id, ref_audio, prompt_text = resolve_voice_reference(
                    voice.voice,
                    repo_root=repo_root,
                    voices_dir=voices_dir,
                )
                ref_wav = _decode_reference_to_wav(ref_audio, refs_tmp, decoded_refs)
                requests_payload.append(
                    _build_request_entry(
                        req_id=task["key"],
                        text=task["text"],
                        voice=voice,
                        ref_wav=ref_wav,
                        prompt_text=prompt_text,
                    )
                )

            req_file = w_dir / "requests.json"
            req_file.write_text(
                json.dumps({"requests": requests_payload}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            cmd = _build_audiocpp_cmd(
                cli_bin=cli_bin,
                model_path=model_path,
                req_file=req_file,
                out_dir=w_out,
                threads=threads,
            )
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            procs.append((w_idx, proc, w_out, shard))

        errors: list[str] = []
        for w_idx, proc, w_out, shard in procs:
            out_text, _ = proc.communicate()
            if proc.returncode != 0:
                tail = "\n".join((out_text or "").splitlines()[-25:])
                errors.append(f"worker {w_idx} exited {proc.returncode}:\n{tail}")
                continue
            for task in shard:
                raw_wav = w_out / f"{task['key']}.wav"
                if not raw_wav.is_file() or raw_wav.stat().st_size <= 44:
                    errors.append(f"worker {w_idx} produced empty audio for {task['key']}")
                    continue
                dst_wav = tts_cache / f"{task['key']}.wav"
                common.normalize_clip_wav(raw_wav, dst_wav)

        if errors:
            raise RuntimeError("audio.cpp synthesis failed:\n" + "\n\n".join(errors))


def _prewarm_batch_cache(
    *,
    manifest_path: Path,
    repo_root: Path,
    cache_dir: Path,
    only_segment: str | None,
) -> None:
    """Synthesize all uncached turns in batched audiocpp_cli sessions before sequential assembly."""
    cfg = common.parse_manifest(manifest_path, repo_root=repo_root)
    items, parse_errors = common.load_script(cfg, only_segment=only_segment)
    if parse_errors:
        return

    tts_cache = cache_dir / "tts" / ENGINE_NAME
    tts_cache.mkdir(parents=True, exist_ok=True)

    seen_keys: set[str] = set()
    uncached: list[dict[str, Any]] = []
    for it in items:
        if it.kind != "turn" or it.speaker not in cfg.voices or not it.speech_text:
            continue
        voice = cfg.voices[it.speaker]
        key = common.turn_cache_key(ENGINE_NAME, ENGINE_VERSION, voice, it.speech_text)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        wav_path = tts_cache / f"{key}.wav"
        if wav_path.is_file() and wav_path.stat().st_size > 44:
            continue
        uncached.append({"key": key, "text": it.speech_text, "voice_spec": voice})

    if not uncached:
        return

    model_path = ensure_model_file(DEFAULT_MODELS_ROOT)
    _run_audiocpp_batch(
        uncached,
        repo_root=repo_root,
        model_path=model_path,
        tts_cache=tts_cache,
    )


def synthesize_single_turn(
    text: str,
    voice: common.VoiceSpec,
    out_wav: Path,
    *,
    repo_root: Path,
    models_root: Path = DEFAULT_MODELS_ROOT,
    voices_dir: Path = DEFAULT_VOICES_DIR,
    cli_bin: Path = DEFAULT_AUDIOCPP_CLI,
) -> None:
    """Fallback single-turn synthesis through audiocpp_cli."""
    cleaned = text.strip()
    if not cleaned:
        common.write_silence_wav(out_wav, 100)
        return
    model_path = ensure_model_file(models_root)
    with tempfile.TemporaryDirectory(prefix="dd-audiocpp-one-") as tmp_dir:
        tmp = Path(tmp_dir)
        _run_audiocpp_batch(
            [{"key": "single", "text": cleaned, "voice_spec": voice}],
            repo_root=repo_root,
            model_path=model_path,
            tts_cache=tmp,
            cli_bin=cli_bin,
            voices_dir=voices_dir,
        )
        shutil.copyfile(tmp / "single.wav", out_wav)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fun-CosyVoice3-0.5B (audio.cpp GGML Q8_0) Deep Dive TTS runner."
    )
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--repo-root", default="/workspace/repo")
    parser.add_argument("--cache-dir", default="/workspace/repo/.cache/deepdive")
    parser.add_argument("--output-dir", default="/workspace/repo/output/deepdives")
    parser.add_argument("--action", required=True, choices=["check", "preview", "build"])
    parser.add_argument("--segment", default=None)
    parser.add_argument("--formats", default=None)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args(argv)

    manifest_path = Path(args.manifest).resolve()
    repo_root = Path(args.repo_root).resolve()
    cache_dir = Path(args.cache_dir).resolve()
    output_dir = Path(args.output_dir).resolve()
    fmts = [f.strip() for f in args.formats.split(",") if f.strip()] if args.formats else None

    try:
        if args.action in ("preview", "build"):
            _prewarm_batch_cache(
                manifest_path=manifest_path,
                repo_root=repo_root,
                cache_dir=cache_dir,
                only_segment=args.segment,
            )
        return common.run_engine_pipeline(
            engine_name=ENGINE_NAME,
            engine_version=ENGINE_VERSION,
            synthesize_fn=lambda text, voice, out_wav: synthesize_single_turn(
                text, voice, out_wav, repo_root=repo_root
            ),
            manifest_path=manifest_path,
            repo_root=repo_root,
            cache_dir=cache_dir,
            output_dir=output_dir,
            action=args.action,
            only_segment=args.segment,
            formats_override=fmts,
            force=args.force,
            strict=args.strict,
        )
    except (OSError, ValueError, RuntimeError, tomllib.TOMLDecodeError) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
