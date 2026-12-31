---
name: validate
description: >-
  Validate an architecture change proposal in docs/proposals/ against the live codebase before
  implementation planning: verify factual claims, find internal and cross-proposal conflicts,
  high-risk changes, and hidden pitfalls, amend the proposal with user approval, and write the
  Validation Record. Use when the user asks to validate or re-check a proposal, or when a
  proposal has no validation record or a stale one before creating project/PLAN_<name>.md.
---

# Proposal Validation Skill

Read `docs/NOTES.md` (if present) and follow [VALIDATE.md](../../VALIDATE.md) strictly across Phases 1–5. Validation never modifies code.
Compute the post-amendment body fingerprint via `agentic/scripts/agentic-lint.py fingerprint`, verify with `agentic-lint.py check --only proposals,validation`, and commit the validated proposal per Phase 5.4 before implementation planning starts.
