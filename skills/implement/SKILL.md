---
name: implement
description: >-
  Implement an architecture change proposal from docs/proposals/ (or a feature, bug fix, or
  refactor) using the phased Planning, Execution, Change Review, and Archival workflow. Use when
  turning a proposal into a local project/PLAN_<name>.md, resuming an active plan, or executing
  code changes with Triad tests, atomic commits, and review. Also handles Trivial changes (typos,
  docs, or a fix of at most 10 lines with a regression test) through the short Trivial Path after
  user confirmation.
---

# Implementation Workflow Skill

Read `docs/NOTES.md` (if present), [WORKFLOW.md](../../WORKFLOW.md), and `agentic/lang/<lang>/<LANG>_WORKFLOW.md` before editing any code.
Classify the change tier first (Trivial Path requires explicit user confirmation before edits; otherwise run Phases 0–6 strictly with Triad tests, atomic commits, Phase 5 review via [REVIEW.md](../../REVIEW.md), and Phase 6 archival).
