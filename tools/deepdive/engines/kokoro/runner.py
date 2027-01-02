#!/usr/bin/env python3
"""Kokoro-82M ONNX TTS engine runner for Deep Dive episodes."""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, "/opt/deepdive")
import common

ENGINE_NAME = "kokoro"
ENGINE_VERSION = "1.0.0"
MODEL_PATH = Path("/opt/deepdive/models/kokoro-v1.0.onnx")
VOICES_PATH = Path("/opt/deepdive/models/voices-v1.0.bin")

LANG_MAP = {
    "en": "en-us",
    "en-us": "en-us",
    "en-gb": "en-gb",
    "es": "es",
    "fr": "fr-fr",
    "it": "it",
    "pt": "pt-br",
    "ja": "ja",
    "zh": "cmn",
}

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def chunk_text(text: str, max_chars: int = 260) -> list[str]:
    """Split long turns at sentence boundaries so Kokoro stays well inside its phoneme limit."""
    if len(text) <= max_chars:
        return [text]
    chunks: list[str] = []
    buf: list[str] = []
    buf_len = 0
    for sent in SENTENCE_SPLIT_RE.split(text):
        sent = sent.strip()
        if not sent:
            continue
        if buf and buf_len + len(sent) + 1 > max_chars:
            chunks.append(" ".join(buf))
            buf = [sent]
            buf_len = len(sent)
        else:
            buf.append(sent)
            buf_len += len(sent) + (1 if buf else 0)
    if buf:
        chunks.append(" ".join(buf))
    return chunks or [text]


class KokoroSynthesizer:
    def __init__(self) -> None:
        from kokoro_onnx import Kokoro  # pylint: disable=import-outside-toplevel

        self._kokoro = Kokoro(str(MODEL_PATH), str(VOICES_PATH))

    def _resolve_voice(self, voice_spec: str):
        """Return a Kokoro voice name or a weighted blended style vector (`v1:0.6+v2:0.4`)."""
        raw = voice_spec.strip()
        if "+" not in raw:
            return raw
        parts = [p.strip() for p in raw.split("+") if p.strip()]
        weighted: list[tuple[str, float]] = []
        total_w = 0.0
        for part in parts:
            if ":" in part:
                name, w_str = part.split(":", 1)
                weight = float(w_str.strip())
            else:
                name, weight = part, 1.0
            if weight <= 0:
                raise ValueError(f"Voice blend weight must be positive in '{voice_spec}'")
            weighted.append((name.strip(), weight))
            total_w += weight
        blended = None
        for name, weight in weighted:
            vec = self._kokoro.get_voice_style(name) * (weight / total_w)
            blended = vec if blended is None else (blended + vec)
        return blended

    def __call__(self, text: str, voice: common.VoiceSpec, out_wav: Path) -> None:
        import numpy as np  # pylint: disable=import-outside-toplevel
        import soundfile as sf  # pylint: disable=import-outside-toplevel

        lang_code = LANG_MAP.get(voice.lang.lower(), "en-us")
        first_voice = voice.voice.split("+", 1)[0].split(":", 1)[0].strip()
        if first_voice.startswith(("bf_", "bm_")) and voice.lang.lower() == "en":
            lang_code = "en-gb"
        resolved_voice = self._resolve_voice(voice.voice)

        parts = []
        sample_rate = 24000
        for chunk in chunk_text(text):
            samples, sr = self._kokoro.create(
                chunk,
                voice=resolved_voice,
                speed=voice.speed,
                lang=lang_code,
            )
            sample_rate = sr
            parts.append(samples)

        combined = np.concatenate(parts) if len(parts) > 1 else parts[0]
        sf.write(str(out_wav), combined, sample_rate)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kokoro Deep Dive TTS runner.")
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

    fmts = [f.strip() for f in args.formats.split(",") if f.strip()] if args.formats else None
    synth_instance: KokoroSynthesizer | None = None

    def lazy_synth(text: str, voice: common.VoiceSpec, out_wav: Path) -> None:
        nonlocal synth_instance
        if synth_instance is None:
            synth_instance = KokoroSynthesizer()
        synth_instance(text, voice, out_wav)

    try:
        return common.run_engine_pipeline(
            engine_name=ENGINE_NAME,
            engine_version=ENGINE_VERSION,
            synthesize_fn=lazy_synth,
            manifest_path=Path(args.manifest).resolve(),
            repo_root=Path(args.repo_root).resolve(),
            cache_dir=Path(args.cache_dir).resolve(),
            output_dir=Path(args.output_dir).resolve(),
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
