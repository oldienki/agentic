---
name: slidecast
description: >-
  Create, localize, check 3-language structural parity, visually verify in light and dark themes,
  build, and pack lightweight blog-ready HTML + inline SVG slidecasts (en/ru/es, dual-theme
  light/dark, plus standalone HTML previewer) from articles, docs, and codebase facts using
  tools/presentation/presentation.py. Use when the user asks to create or update a multilingual
  blog slidecast or interactive embedded slide deck.
---

# Multilingual Dual-Theme Blog Slidecast Skill

Read `docs/NOTES.md` (if present) and follow [SLIDECAST.md](../../SLIDECAST.md) strictly across Phases 0–6 using [presentation.py](../../tools/presentation/presentation.py).
Default to `engine = "typst"` (`slide_format = "html"`, semantic HTML + inline Mermaid SVG) in three languages (`en`, `ru`, `es`) and two themes (`light`, `dark`), verify `check-parity --strict` and visual QA in both themes before handoff, and never link to `docs/proposals/`.
