---
name: presentation
description: >-
  Create, edit, lint, visually verify, and build technical presentations from modular Markdown
  segments and Presentation.toml manifests using Dockerized rendering engines (Marp + Mermaid).
  Use when the user asks to create or update a slide deck, architecture walkthrough, or
  presentation under docs/presentations/.
---

# Presentation Authoring & Build Skill

Follow the complete workflow, slide hygiene rules, and CLI reference in [PRESENTATION.md](../../PRESENTATION.md).

## Quick Execution Checklist

1. Read [PRESENTATION.md](../../PRESENTATION.md) before creating or editing any presentation.
2. Follow Phases 0–5 strictly:
   - **Phase 0:** Verify the engine Docker image is available (run `build-image --engine marp` via [presentation.py](../../tools/presentation/presentation.py) if missing).
   - **Phase 1:** Align on audience, language (default English; localized decks use `<doc-name>-<lang>`), formats (`pdf`/`html`), theme, and segment storyboard before writing slides.
   - **Phase 2:** Ground all technical claims, diagrams, and numbers in the actual codebase and `docs/` (never link to `docs/proposals/`).
   - **Phase 3:** Author modular segments in `docs/presentations/src/<doc-name>/` ordered by `Presentation.toml`; keep slides concise and place detailed narration in speaker notes (`<!-- ... -->`).
   - **Phase 4:** Run `presentation.py check <doc-name>` and `presentation.py preview <doc-name>`, visually inspect every changed slide PNG, and fix any overflow or layout issues.
   - **Phase 5:** Run `presentation.py build <doc-name>` to write final read-only outputs into `docs/presentations/<doc-name>.<ext>`.
