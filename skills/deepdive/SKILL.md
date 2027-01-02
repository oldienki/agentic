---
name: deepdive
description: >-
  Create, lint, preview, synthesize, and pack NotebookLM-style two-host technical audio,
  slide-synchronized video (MP4), and dual-theme narrated slidecast bundles (plus standalone HTML
  previewers) locally using Dockerized CPU TTS engines (Kokoro for English/Spanish, Fun-CosyVoice3
  default + Silero v5 / Piper for Russian) from project docs, codebase facts, and presentations. Use when the user asks for
  an audio deep dive, podcast walkthrough, spoken overview, slidecast, or narrated slide video
  under docs/deepdives/.
---

# Technical Audio & Slide-Video Deep Dive Skill

Read `docs/NOTES.md` (if present) and follow [DEEPDIVE.md](../../DEEPDIVE.md) strictly across Phases 0–5 using [deepdive.py](../../tools/deepdive/deepdive.py).
Verify audio previews before final build, keep compiled media in `output/deepdives/` (gitignored), and never link to `docs/proposals/`.
