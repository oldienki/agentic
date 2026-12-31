---
name: article
description: >-
  Write or update human-facing technical documentation and topic articles under
  docs/articles/<slug>.md or docs/<slug>.md in natural, readable prose. Use when the user asks to
  explain a subsystem, design principle, or engineering topic for human readers rather than writing
  a rigid AI specification.
---

# Human-Facing Technical Article Skill

Follow the complete workflow in [ARTICLE.md](../../ARTICLE.md).

## Quick Execution Checklist

1. Read [ARTICLE.md](../../ARTICLE.md) before drafting any human-facing documentation.
2. Follow Phases 1–4 strictly:
   - **Phase 1:** Ground every claim in the actual codebase and existing `docs/` (proposals are source material only — never link to `docs/proposals/` or `docs/proposals/done/`).
   - **Phase 2:** Distill the core problem, general mechanism, and main trade-offs; keep non-essential implementation details behind links to source files and technical docs.
   - **Phase 3:** Draft the article in `docs/articles/<slug>.md` (or `docs/<slug>.md`) in natural, readable prose tailored to humans (exempt from [STYLE.md](../../STYLE.md) sentence limits), citing implementing commits by short hash when needed.
   - **Phase 4:** Verify factual accuracy against the codebase, readability, and working relative links before finishing.
