#!/usr/bin/env python3
"""Silero TTS v5 (Russian, 48kHz CPU) engine runner for Deep Dive episodes."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any

sys.path.insert(0, "/opt/deepdive")
import common  # pylint: disable=import-error,wrong-import-position

ENGINE_NAME = "silero"
ENGINE_VERSION = "5.0.0"
MODEL_PATH = Path("/opt/deepdive/models/v5_ru.pt")
SAMPLE_RATE = 48000
AVAILABLE_SPEAKERS = ("aidar", "baya", "kseniya", "xenia", "eugene")

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?…])\s+")


def chunk_text(text: str, max_chars: int = 600) -> list[str]:
    """Split long turns at sentence boundaries so Silero stays well inside its length limit."""
    cleaned = text.strip()
    if len(cleaned) <= max_chars:
        return [cleaned] if cleaned else []
    chunks: list[str] = []
    buf: list[str] = []
    buf_len = 0
    for sent in SENTENCE_SPLIT_RE.split(cleaned):
        sent = sent.strip()
        if not sent:
            continue
        if buf and buf_len + len(sent) + 1 > max_chars:
            chunks.append(" ".join(buf))
            buf = [sent]
            buf_len = len(sent)
        else:
            buf.append(sent)
            buf_len += len(sent) + (1 if len(buf) > 1 else 0)
    if buf:
        chunks.append(" ".join(buf))
    return chunks or [cleaned]


def _atempo_chain(speed: float) -> str:
    """Build an ffmpeg atempo filter chain supporting speeds outside [0.5, 2.0]."""
    clamped = max(0.5, min(2.0, float(speed)))
    return f"atempo={clamped:.4f}"


class SileroSynthesizer:
    def __init__(self) -> None:
        import torch  # pylint: disable=import-outside-toplevel

        if not MODEL_PATH.is_file():
            raise RuntimeError(f"Silero model not found in image: {MODEL_PATH}")
        torch.set_num_threads(max(1, min(8, os.cpu_count() or 4)))
        importer = torch.package.PackageImporter(str(MODEL_PATH))
        self._model: Any = importer.load_pickle("tts_models", "model")
        self._model.to(torch.device("cpu"))

    def __call__(self, text: str, voice: common.VoiceSpec, out_wav: Path) -> None:
        import numpy as np  # pylint: disable=import-outside-toplevel
        import soundfile as sf  # pylint: disable=import-outside-toplevel

        speaker = voice.voice.strip().lower()
        if speaker not in AVAILABLE_SPEAKERS:
            raise ValueError(
                f"Silero RU voice '{voice.voice}' not supported. "
                f"Available: {', '.join(AVAILABLE_SPEAKERS)}"
            )

        parts = []
        for chunk in chunk_text(text):
            audio = self._model.apply_tts(
                text=chunk,
                speaker=speaker,
                sample_rate=SAMPLE_RATE,
                put_accent=True,
                put_yo=True,
                put_stress_homo=True,
                put_yo_homo=True,
            )
            parts.append(audio.cpu().numpy())

        if not parts:
            common.write_silence_wav(out_wav, 100)
            return

        combined = np.concatenate(parts) if len(parts) > 1 else parts[0]
        if abs(voice.speed - 1.0) <= 0.01:
            sf.write(str(out_wav), combined, SAMPLE_RATE)
            return

        with tempfile.NamedTemporaryFile(suffix=".wav", dir=str(out_wav.parent), delete=False) as tmp:
            raw_wav = Path(tmp.name)
        try:
            sf.write(str(raw_wav), combined, SAMPLE_RATE)
            res = subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(raw_wav),
                    "-af",
                    _atempo_chain(voice.speed),
                    "-ar",
                    str(SAMPLE_RATE),
                    "-ac",
                    "1",
                    str(out_wav),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
            )
            if res.returncode != 0:
                raise RuntimeError(f"ffmpeg atempo failed: {res.stderr.strip()}")
        finally:
            if raw_wav.exists():
                raw_wav.unlink()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Silero v5 Deep Dive TTS runner (Russian).")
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
    synth_instance: SileroSynthesizer | None = None

    def lazy_synth(text: str, voice: common.VoiceSpec, out_wav: Path) -> None:
        nonlocal synth_instance
        if synth_instance is None:
            synth_instance = SileroSynthesizer()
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
