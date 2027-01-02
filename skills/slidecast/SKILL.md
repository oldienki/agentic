---
name: slidecast
description: >-
  Create, localize, optionally narrate with 2–3 DeepDive personas, check 3-language structural
  parity, visually verify in light and dark themes, build, and pack lightweight blog-ready HTML +
  inline SVG slidecasts (en/ru/es, dual-theme light/dark, plus single-page HTML player with PLAY,
  speaker roles, and interactive transcript) from articles, docs, and codebase facts using
  tools/presentation/presentation.py and tools/deepdive/deepdive.py. Use when the user asks to
  create or update a multilingual blog slidecast or narrated interactive slide deck.
---

# Multilingual Dual-Theme Blog Slidecast Skill

Read `docs/NOTES.md` (if present) and follow [SLIDECAST.md](../../SLIDECAST.md) strictly across Phases 0–6 using [presentation.py](../../tools/presentation/presentation.py) (and [deepdive.py](../../tools/deepdive/deepdive.py) when 2–3 persona audio narration is requested).
Default to `engine = "typst"` (`slide_format = "html"`, semantic HTML + inline Mermaid SVG) in three languages (`en`, `ru`, `es`) and two themes (`light`, `dark`), honor explicit author directives or propose a storyboard/cast when absent, verify `check-parity --strict` and visual QA in both themes before handoff, and never link to `docs/proposals/`.
