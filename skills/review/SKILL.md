---
name: review
description: >-
  Run a multi-pass, role-based code review of a diff, branch, commit range, or set of files using
  agentic/REVIEW.md and language supplements in agentic/lang/<lang>/REVIEW.md (Rust, F#, Python,
  Go, Bash/POSIX sh), or the Baseline Change Review Checklist for other languages. Produces
  REVIEW_PLAN.md, INTERMEDIATE_REVIEW.md, and FINAL_REVIEW.md with a verdict. Use when the user
  asks to review code, audit a PR, inspect a diff, or when WORKFLOW.md Phase 5 reviews a plan.
---

# Role-Based Code Review Skill

Read `docs/NOTES.md` (if present), [REVIEW.md](../../REVIEW.md), and the matching language supplement(s) (`lang/<lang>/REVIEW.md`) before inspecting code.
Write review artifacts to `project/reviews/<review_name>/` (never commit them), propose [REVIEW_AGENTS.md](../../REVIEW_AGENTS.md) only with user approval, and edit no code outside [WORKFLOW.md](../../WORKFLOW.md) Phase 5.3.
