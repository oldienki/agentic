---
name: presentation
description: >-
  Create, edit, lint, visually verify, and build technical slide decks (PDF, standalone HTML,
  PPTX, or ad-hoc slidecast bundles) from modular Markdown or Typst segments and Presentation.toml
  manifests using Dockerized rendering engines (Marp for PDF/HTML/PPTX/WebP, Typst for HTML/SVG
  slidecasts, plus Mermaid). Use when the user asks to create or update a slide deck, talk, or
  presentation under docs/presentations/ (for 3-language dual-theme blog slidecasts, prefer the
  slidecast skill).
---

# Presentation Authoring & Build Skill

Read `docs/NOTES.md` (if present) and follow [PRESENTATION.md](../../PRESENTATION.md) strictly across Phases 0–5 using [presentation.py](../../tools/presentation/presentation.py).
Always visually inspect rendered preview PNGs before final build and never link to `docs/proposals/`.
