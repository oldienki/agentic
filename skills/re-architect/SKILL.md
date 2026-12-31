---
name: re-architect
description: >-
  Create or incrementally update docs/ARCHITECTURE.md by extracting the real architecture,
  components, data flows, trust boundaries, invariants, and architectural debt from the codebase
  (optionally using the ghidra skill for closed-source binary or SDK dependencies). Use when
  docs/ARCHITECTURE.md is missing, stale after implementation changes, or needs a system map.
---

# Architecture Extraction Skill (`docs/ARCHITECTURE.md`)

Follow the complete workflow in [REARCHITECT.md](../../REARCHITECT.md).

## Quick Execution Checklist

1. Read [REARCHITECT.md](../../REARCHITECT.md) before analyzing or updating `docs/ARCHITECTURE.md`.
2. Check if `docs/ARCHITECTURE.md` already exists:
   - If present, run the Incremental Updates procedure by comparing `HEAD` against the `Base commit` tag and updating only affected sections and diagrams.
   - If missing, run the full 4-step Discovery Protocol (skeleton, entrypoints, domain types, integration points, and `docs/re-notes/`).
3. Consult the language-specific guide (`agentic/lang/<lang>/<LANG>_ARCHITECT.md`) when available.
4. For closed-source binaries, proprietary SDKs, or firmware blobs affecting system boundaries, invoke the `ghidra` skill ([../ghidra/SKILL.md](../ghidra/SKILL.md) / [GHIDRA.md](../../GHIDRA.md)) scoped strictly to architectural questions.
5. Write or update `docs/ARCHITECTURE.md` following the template, [STYLE.md](../../STYLE.md), and Mermaid conventions (no `C4*` diagrams, max 30 nodes per diagram), and update the header `Generated` date and `Base commit` hash.
