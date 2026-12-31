---
name: request
description: >-
  Investigate an upstream dependency defect, missing API, missing feature, or API ergonomics gap,
  build a standalone minimal reproduction, and draft a self-contained upstream request under
  docs/upstream/<package>-<slug>.md. Use when filing a bug report or feature request against an
  external crate, Go module, or Python package.
---

# Upstream Dependency Request Skill

Read `docs/NOTES.md` (if present) and follow [REQUEST.md](../../REQUEST.md) strictly across Phases 1–4 and [STYLE.md](../../STYLE.md).
Verify the issue in resolved upstream source first, pin exact versions with a standalone reproduction, and strip proprietary downstream details before delivery.
