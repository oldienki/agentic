---
name: re-architect
description: >-
  Create or incrementally update docs/ARCHITECTURE.md by extracting the real architecture,
  components, data flows, trust boundaries, invariants, and architectural debt from the codebase
  (optionally using the ghidra skill for closed-source binary or SDK dependencies). Use when
  docs/ARCHITECTURE.md is missing, stale after implementation changes, or needs a system map.
---

# Architecture Extraction Skill

Read `docs/NOTES.md` (if present) and follow [REARCHITECT.md](../../REARCHITECT.md) and [STYLE.md](../../STYLE.md) to create or incrementally update `docs/ARCHITECTURE.md`.
Use `agentic/lang/<lang>/<LANG>_ARCHITECT.md` when available, invoke [GHIDRA.md](../../GHIDRA.md) for opaque binary dependencies, and update the header `Generated` date and `Base commit` hash.
