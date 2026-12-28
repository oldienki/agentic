#!/usr/bin/env python3
"""Piper ONNX TTS engine runner (RU + EN) for Deep Dive episodes."""

from __future__ import annotations

import argparse
import sys
import tomllib
import wave
from pathlib import Path
from typing import Any

sys.path.insert(0, "/opt/deepdive")
import common  # pylint: disable=import-error,wrong-import-position

ENGINE_NAME = "piper"
ENGINE_VERSION = "1.0.0"
VOICES_DIR = Path("/opt/deepdive/voices")


class PiperSynthesizer:
    def __init__(self) -> None:
        self._loaded: dict[str, Any] = {}

    def _get_voice(self, voice_name: str) -> Any:
        if voice_name in self._loaded:
            return self._loaded[voice_name]
        from piper import PiperVoice  # pylint: disable=import-outside-toplevel

        onnx_path = VOICES_DIR / f"{voice_name}.onnx"
        cfg_path = VOICES_DIR / f"{voice_name}.onnx.json"
        if not onnx_path.is_file() or not cfg_path.is_file():
            avail = ", ".join(sorted(p.stem for p in VOICES_DIR.glob("*.onnx")))
            raise ValueError(
                f"Piper voice '{voice_name}' not installed in image. Available: {avail}"
            )
        voice_obj = PiperVoice.load(str(onnx_path), config_path=str(cfg_path))
        self._loaded[voice_name] = voice_obj
        return voice_obj

    def __call__(self, text: str, voice: common.VoiceSpec, out_wav: Path) -> None:
        voice_obj = self._get_voice(voice.voice)
        length_scale = 1.0 / max(0.5, min(2.0, voice.speed))

        with wave.open(str(out_wav), "wb") as wf:
            if hasattr(voice_obj, "synthesize_wav"):
                try:
                    from piper.config import SynthesisConfig  # pylint: disable=import-outside-toplevel

                    syn_cfg = SynthesisConfig(length_scale=length_scale)
                    voice_obj.synthesize_wav(text, wf, syn_config=syn_cfg)
                    return
                except ImportError:
                    voice_obj.synthesize_wav(text, wf)
                    return
            voice_obj.synthesize(text, wf, length_scale=length_scale)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Piper Deep Dive TTS runner.")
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
    synth = PiperSynthesizer()

    try:
        return common.run_engine_pipeline(
            engine_name=ENGINE_NAME,
            engine_version=ENGINE_VERSION,
            synthesize_fn=synth,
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
