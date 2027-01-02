#!/usr/bin/env python3
"""Fun-CosyVoice3-0.5B (24 kHz CPU, zero-shot voice cloning) Deep Dive TTS runner."""

from __future__ import annotations

import argparse
import fcntl
import json
import multiprocessing
import os
import subprocess
import sys
import tempfile
import traceback
try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 container fallback
    import tomli as tomllib  # type: ignore[no-redef]
import types
from pathlib import Path
from typing import Any


def _ensure_writable_runtime_caches() -> None:
    """Create per-UID writable cache dirs in /tmp so non-root runs work for any --user uid:gid."""
    uid = os.getuid() if hasattr(os, "getuid") else 0
    base = Path(tempfile.gettempdir()) / f"dd-cosyvoice-cache-{uid}"
    dirs = {
        "XDG_CACHE_HOME": base,
        "HF_HOME": base / "huggingface",
        "MPLCONFIGDIR": base / "matplotlib",
        "NUMBA_CACHE_DIR": base / "numba",
    }
    for env_key, path in dirs.items():
        path.mkdir(parents=True, exist_ok=True)
        os.environ[env_key] = str(path)


_ensure_writable_runtime_caches()

# Allow importing common.py both inside the container (/opt/deepdive) and on host (tests)
_RUNNER_DIR = Path(__file__).resolve().parent
for _cand in ("/opt/deepdive", str(_RUNNER_DIR.parent.parent)):
    if Path(_cand).is_dir() and _cand not in sys.path:
        sys.path.insert(0, _cand)
import common  # pylint: disable=import-error,wrong-import-position

ENGINE_NAME = "cosyvoice"
ENGINE_VERSION = "3.0.0"
MODEL_REPO = "FunAudioLLM/Fun-CosyVoice3-0.5B-2512"
MODEL_SUBDIR = "Fun-CosyVoice3-0.5B-2512"
HF_RESOLVE_BASE = f"https://huggingface.co/{MODEL_REPO}/resolve/main"
PROMPT_PREFIX = "You are a helpful assistant.<|endofprompt|>"
SAMPLE_RATE = 24000

DEFAULT_MODELS_ROOT = Path(os.environ.get("DEEPDIVE_MODELS_DIR", "/opt/deepdive/models-cache"))
DEFAULT_VOICES_DIR = Path(
    os.environ.get(
        "DEEPDIVE_COSYVOICE_VOICES_DIR",
        "/opt/deepdive/voices" if Path("/opt/deepdive/voices").is_dir() else str(_RUNNER_DIR / "voices"),
    )
)
DEFAULT_REPO_DIR = Path(os.environ.get("COSYVOICE_REPO", "/opt/deepdive/CosyVoice"))

# Required files in Fun-CosyVoice3-0.5B-2512 (CosyVoice-BlankEN/model.safetensors is NOT needed
# because _FastQwen2Encoder instantiates from config.json and llm.pt loads all weights strict=True).
MODEL_FILES: tuple[tuple[str, int], ...] = (
    ("cosyvoice3.yaml", 1000),
    ("CosyVoice-BlankEN/config.json", 100),
    ("CosyVoice-BlankEN/generation_config.json", 50),
    ("CosyVoice-BlankEN/merges.txt", 100_000),
    ("CosyVoice-BlankEN/tokenizer_config.json", 100),
    ("CosyVoice-BlankEN/vocab.json", 100_000),
    ("campplus.onnx", 1_000_000),
    ("hift.pt", 10_000_000),
    ("speech_tokenizer_v3.onnx", 100_000_000),
    ("flow.pt", 100_000_000),
    ("llm.pt", 100_000_000),
)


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


def ensure_model_files(models_root: Path = DEFAULT_MODELS_ROOT) -> Path:
    """Ensure Fun-CosyVoice3-0.5B-2512 weights exist in the persistent host models cache."""
    model_dir = (models_root / MODEL_SUBDIR).resolve()
    model_dir.mkdir(parents=True, exist_ok=True)
    lock_path = models_root / f".{MODEL_SUBDIR}.lock"

    with lock_path.open("w", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        try:
            for rel_path, min_bytes in MODEL_FILES:
                dst = model_dir / rel_path
                if dst.is_file() and dst.stat().st_size >= min_bytes:
                    continue
                dst.parent.mkdir(parents=True, exist_ok=True)
                part = dst.with_name(dst.name + ".part")
                url = f"{HF_RESOLVE_BASE}/{rel_path}"
                print(f"[cosyvoice] Downloading {MODEL_SUBDIR}/{rel_path}...", flush=True)
                res = subprocess.run(
                    ["curl", "-fL", "--retry", "3", "-C", "-", url, "-o", str(part)],
                    check=False,
                )
                if res.returncode != 0 or not part.is_file() or part.stat().st_size < min_bytes:
                    raise RuntimeError(
                        f"Failed to download {url} into {dst} "
                        "(check network connectivity or pre-populate ~/.cache/deepdive/models)"
                    )
                os.replace(part, dst)
        finally:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)

    return model_dir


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
    """Choose CPU worker count (default 2 on >=16-core, >=16 GiB hosts when >=4 turns uncached)."""
    env_val = os.environ.get("COSYVOICE_WORKERS", "").strip()
    if env_val:
        try:
            return max(1, min(int(env_val), max(1, uncached_turns)))
        except ValueError as exc:
            raise ValueError(f"Invalid COSYVOICE_WORKERS='{env_val}'") from exc
    if uncached_turns < 4:
        return 1
    cpus = os.cpu_count() or 1
    if cpus >= 16 and _available_ram_gb() >= 16.0:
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
    # Physical cores heuristic: stay within one NUMA socket (~12 threads max per worker)
    physical = max(1, cpus // 2) if cpus >= 16 else cpus
    return max(1, min(12, physical // max(1, workers)))


def _decode_reference_to_wav(src_audio: Path, tmp_dir: Path) -> Path:
    dst_wav = tmp_dir / f"ref_{abs(hash(str(src_audio)))}.wav"
    if dst_wav.is_file():
        return dst_wav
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
    return dst_wav


def _atempo_chain(speed: float) -> str:
    clamped = max(0.5, min(2.0, float(speed)))
    return f"atempo={clamped:.4f}"


def _import_cosyvoice_automodel(cosy_repo: Path):
    """Import CosyVoice AutoModel cleanly with training-only stubs and fast Qwen2 config init."""
    repo_str = str(cosy_repo)
    matcha_str = str(cosy_repo / "third_party" / "Matcha-TTS")
    for p in (matcha_str, repo_str):
        if p not in sys.path:
            sys.path.insert(0, p)

    if "modelscope" not in sys.modules:
        ms = types.ModuleType("modelscope")
        ms.snapshot_download = lambda *a, **kw: (_ for _ in ()).throw(
            RuntimeError("modelscope disabled; model_dir must be local")
        )
        sys.modules["modelscope"] = ms
    if "pyarrow" not in sys.modules:
        pa = types.ModuleType("pyarrow")
        pa.__version__ = "18.1.0"
        pa_pq = types.ModuleType("pyarrow.parquet")
        pa.parquet = pa_pq
        sys.modules["pyarrow"] = pa
        sys.modules["pyarrow.parquet"] = pa_pq
    if "pyworld" not in sys.modules:
        sys.modules["pyworld"] = types.ModuleType("pyworld")

    import torch  # pylint: disable=import-outside-toplevel
    from transformers import Qwen2Config, Qwen2ForCausalLM  # pylint: disable=import-outside-toplevel
    import cosyvoice.llm.llm as cv_llm  # pylint: disable=import-error,import-outside-toplevel

    class _FastQwen2Encoder(torch.nn.Module):
        def __init__(self, pretrain_path: str):
            super().__init__()
            cfg = Qwen2Config.from_pretrained(pretrain_path)
            self.model = Qwen2ForCausalLM(cfg)

        def forward(self, xs: torch.Tensor, xs_lens: torch.Tensor):
            t_len = xs.size(1)
            masks = ~cv_llm.make_pad_mask(xs_lens, t_len)
            outs = self.model(
                inputs_embeds=xs,
                attention_mask=masks,
                output_hidden_states=True,
                return_dict=True,
            )
            return outs.hidden_states[-1], masks.unsqueeze(1)

        def forward_one_step(self, xs, masks, cache=None):
            input_masks = masks[:, -1, :]
            outs = self.model(
                inputs_embeds=xs,
                attention_mask=input_masks,
                output_hidden_states=True,
                return_dict=True,
                use_cache=True,
                past_key_values=cache,
            )
            return outs.hidden_states[-1], outs.past_key_values

    cv_llm.Qwen2Encoder = _FastQwen2Encoder
    from cosyvoice.cli.cosyvoice import AutoModel  # pylint: disable=import-error,import-outside-toplevel

    return AutoModel


class CosyVoiceSynthesizer:
    def __init__(
        self,
        *,
        repo_root: Path,
        models_root: Path = DEFAULT_MODELS_ROOT,
        voices_dir: Path = DEFAULT_VOICES_DIR,
        cosy_repo: Path = DEFAULT_REPO_DIR,
        threads: int | None = None,
    ) -> None:
        import torch  # pylint: disable=import-outside-toplevel

        self._repo_root = repo_root
        self._voices_dir = voices_dir
        self._tmp_dir = Path(tempfile.mkdtemp(prefix="dd-cosy-refs-"))
        self._cached_spks: dict[str, tuple[str, Path]] = {}  # spk_id -> (mode, wav_path)

        num_threads = threads or choose_threads_per_worker(1)
        torch.set_num_threads(num_threads)

        model_dir = ensure_model_files(models_root)
        auto_model = _import_cosyvoice_automodel(cosy_repo)
        self._model: Any = auto_model(model_dir=str(model_dir), fp16=False)
        self._sample_rate = int(getattr(self._model, "sample_rate", SAMPLE_RATE))

    def _ensure_speaker(self, voice: common.VoiceSpec) -> tuple[str, str, Path]:
        spk_id, ref_audio, prompt_text = resolve_voice_reference(
            voice.voice,
            repo_root=self._repo_root,
            voices_dir=self._voices_dir,
        )
        if spk_id in self._cached_spks:
            mode, wav_path = self._cached_spks[spk_id]
            return spk_id, mode, wav_path

        wav_path = _decode_reference_to_wav(ref_audio, self._tmp_dir)
        if prompt_text:
            full_prompt = (
                prompt_text if "<|endofprompt|>" in prompt_text else f"{PROMPT_PREFIX}{prompt_text}"
            )
            self._model.add_zero_shot_spk(full_prompt, str(wav_path), spk_id)
            self._cached_spks[spk_id] = ("zero_shot", wav_path)
            return spk_id, "zero_shot", wav_path

        self._cached_spks[spk_id] = ("cross_lingual", wav_path)
        return spk_id, "cross_lingual", wav_path

    def __call__(self, text: str, voice: common.VoiceSpec, out_wav: Path) -> None:
        import numpy as np  # pylint: disable=import-outside-toplevel
        import soundfile as sf  # pylint: disable=import-outside-toplevel

        cleaned = text.strip()
        if not cleaned:
            common.write_silence_wav(out_wav, 100)
            return

        spk_id, mode, wav_path = self._ensure_speaker(voice)
        parts = []
        if mode == "zero_shot":
            gen = self._model.inference_zero_shot(
                cleaned,
                "",
                "",
                zero_shot_spk_id=spk_id,
                stream=False,
            )
        else:
            gen = self._model.inference_cross_lingual(
                f"{PROMPT_PREFIX}{cleaned}",
                str(wav_path),
                stream=False,
            )
        for out in gen:
            parts.append(out["tts_speech"].squeeze(0).detach().cpu().numpy())

        if not parts:
            common.write_silence_wav(out_wav, 100)
            return

        combined = np.concatenate(parts).astype(np.float32)
        if abs(voice.speed - 1.0) <= 0.01:
            sf.write(str(out_wav), combined, self._sample_rate)
            return

        with tempfile.NamedTemporaryFile(suffix=".wav", dir=str(out_wav.parent), delete=False) as tmp:
            raw_wav = Path(tmp.name)
        try:
            sf.write(str(raw_wav), combined, self._sample_rate)
            res = subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-i",
                    str(raw_wav),
                    "-af",
                    _atempo_chain(voice.speed),
                    "-ar",
                    str(self._sample_rate),
                    "-ac",
                    "1",
                    str(out_wav),
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            if res.returncode != 0:
                raise RuntimeError(f"ffmpeg atempo failed: {res.stderr.strip()}")
        finally:
            if raw_wav.exists():
                raw_wav.unlink()


def _worker_synth_shard(payload: dict[str, Any]) -> int:
    _ensure_writable_runtime_caches()
    repo_root = Path(payload["repo_root"])
    tts_cache = Path(payload["tts_cache"])
    threads = int(payload["threads"])
    worker_id = int(payload["worker_id"])
    tasks = payload["tasks"]

    try:
        synth = CosyVoiceSynthesizer(repo_root=repo_root, threads=threads)
        total = len(tasks)
        for idx, task in enumerate(tasks, start=1):
            wav_path = tts_cache / f"{task['key']}.wav"
            if wav_path.is_file() and wav_path.stat().st_size > 44:
                continue
            voice = common.VoiceSpec(
                speaker=task["speaker"],
                voice=task["voice"],
                speed=float(task["speed"]),
                lang=task["lang"],
                role=task["role"],
            )
            print(
                f"[cosyvoice w{worker_id} {idx}/{total}] {voice.speaker}: {task['text'][:60]}...",
                flush=True,
            )
            with tempfile.TemporaryDirectory(prefix=f"dd-cosy-w{worker_id}-") as tmp_dir:
                raw_wav = Path(tmp_dir) / "raw.wav"
                synth(task["text"], voice, raw_wav)
                if not raw_wav.is_file() or raw_wav.stat().st_size <= 44:
                    raise RuntimeError(
                        f"CosyVoice worker {worker_id} produced empty audio for key {task['key']}"
                    )
                common.normalize_clip_wav(raw_wav, wav_path)
        return total
    except Exception as exc:
        traceback.print_exc()
        raise RuntimeError(f"CosyVoice worker {worker_id} failed: {exc}") from None


def _prewarm_parallel_cache(
    *,
    manifest_path: Path,
    repo_root: Path,
    cache_dir: Path,
    only_segment: str | None,
) -> None:
    """Pre-synthesize uncached turns across multiple CPU workers before sequential assembly."""
    cfg = common.parse_manifest(manifest_path)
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
        uncached.append(
            {
                "key": key,
                "speaker": voice.speaker,
                "voice": voice.voice,
                "speed": voice.speed,
                "lang": voice.lang,
                "role": voice.role,
                "text": it.speech_text,
            }
        )

    workers = choose_worker_count(len(uncached))
    if workers <= 1 or len(uncached) < 2:
        return

    # Download model files once cleanly before spawning workers
    ensure_model_files(DEFAULT_MODELS_ROOT)
    threads = choose_threads_per_worker(workers)
    print(
        f"[cosyvoice] Pre-synthesizing {len(uncached)} uncached turn(s) "
        f"with {workers} CPU workers ({threads} threads each)...",
        flush=True,
    )

    # Round-robin balance by text length (longest first)
    ordered = sorted(uncached, key=lambda t: len(t["text"]), reverse=True)
    shards: list[list[dict[str, Any]]] = [[] for _ in range(workers)]
    for i, task in enumerate(ordered):
        shards[i % workers].append(task)

    ctx = multiprocessing.get_context("spawn")
    payloads = [
        {
            "worker_id": idx + 1,
            "repo_root": str(repo_root),
            "tts_cache": str(tts_cache),
            "threads": threads,
            "tasks": shard,
        }
        for idx, shard in enumerate(shards)
        if shard
    ]
    with ctx.Pool(processes=len(payloads)) as pool:
        pool.map(_worker_synth_shard, payloads)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fun-CosyVoice3-0.5B Deep Dive TTS runner.")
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

    synth_instance: CosyVoiceSynthesizer | None = None

    def lazy_synth(text: str, voice: common.VoiceSpec, out_wav: Path) -> None:
        nonlocal synth_instance
        if synth_instance is None:
            synth_instance = CosyVoiceSynthesizer(repo_root=repo_root)
        synth_instance(text, voice, out_wav)

    try:
        if args.action in ("preview", "build"):
            _prewarm_parallel_cache(
                manifest_path=manifest_path,
                repo_root=repo_root,
                cache_dir=cache_dir,
                only_segment=args.segment,
            )
        return common.run_engine_pipeline(
            engine_name=ENGINE_NAME,
            engine_version=ENGINE_VERSION,
            synthesize_fn=lazy_synth,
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
