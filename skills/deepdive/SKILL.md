---
name: deepdive
description: >-
  Create, lint, preview, and synthesize NotebookLM-style two-host technical audio and
  slide-synchronized video (MP4) Deep Dive episodes locally using Dockerized ONNX TTS engines
  (Kokoro for English, Piper for Russian/English) from project docs, codebase facts, and
  presentations. Use when the user asks for an audio deep dive, podcast walkthrough, spoken
  overview, or narrated slide video under docs/deepdives/.
---

# Technical Audio & Slide-Video Deep Dive Skill

Follow the complete workflow, dialogue guidelines, slide-sync rules, and CLI reference in [DEEPDIVE.md](../../DEEPDIVE.md).

## Quick Execution Checklist

1. Read [DEEPDIVE.md](../../DEEPDIVE.md) before authoring or synthesizing any episode.
2. Follow Phases 0–5 strictly:
   - **Phase 0:** Verify the required local TTS Docker image exists (`build-image --engine kokoro` or `piper` via [deepdive.py](../../tools/deepdive/deepdive.py)); if building `mp4`, verify the presentation engine image (`presentation-marp`) is also available.
   - **Phase 1:** Align on sources (docs, presentations + speaker notes), language (default English, localized `<slug>-<lang>`), output formats (`mp3`, slide-synced `mp4`, or both), target duration, and segment outline.
   - **Phase 2:** Ground all technical claims and scenarios in the actual codebase and docs (never link to `docs/proposals/`).
   - **Phase 3:** Author conversational `**Speaker:**` segments under `docs/deepdives/src/<slug>/` with a `[pronunciation]` glossary in `DeepDive.toml`; for `mp4`, link `presentation = "<doc-name>"` and place `<!-- slide: ... -->` cues at natural topic shifts (prefer stable refs like `title` or `overview.md#1`).
   - **Phase 4:** Run `deepdive.py check <slug> --strict`, synthesize a segment preview (`deepdive.py preview <slug> --segment ...`), listen to verify pronunciation and speaker speed/pacing, and check slide transitions for `mp4`.
   - **Phase 5:** Run `deepdive.py build <slug>` to write loudness-normalized audio/video (`mp3`, `mp4` with chapters and soft subtitles) to `output/deepdives/<slug>.<ext>` (gitignored).
