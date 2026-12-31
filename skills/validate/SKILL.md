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

Follow the complete workflow in [VALIDATE.md](../../VALIDATE.md).

## Quick Execution Checklist

1. Read [VALIDATE.md](../../VALIDATE.md) and `docs/NOTES.md` (if present) before reading the proposal. Validation never modifies code.
2. Follow Phases 1–5 strictly:
   - **Phase 1:** Pick the target proposal (ask if several exist and none was named). Read it fully, plus `docs/ARCHITECTURE.md`, `docs/TESTING_NOTES.md`, `agentic/lang/<lang>/<LANG>_ARCHITECT.md` and `notes/`, other active proposals, and the source files it touches.
   - **Phase 2:** Verify every factual claim: referenced paths and symbols exist, the Current Architecture section matches the code, "Files to touch" lists are complete (search for missed callers and importers), steps are feasible with the real toolchain.
   - **Phase 3:** Check self-consistency across Sections 4–8, conflicts with other proposals and active `project/PLAN_*.md` files, and conflicts with `agentic/AGENTS.md` Non-Negotiable Rules, `docs/NOTES.md`, and `docs/ARCHITECTURE.md`.
   - **Phase 4:** Evaluate High-Risk Categories from [WORKFLOW.md](../../WORKFLOW.md) and actively search for concurrency, migration, partial-failure, operational, silent-breakage, and test-gap pitfalls, plus implementer risk.
   - **Phase 5:** Report findings ordered by severity (`critical` / `warning` / `note`) with location, evidence, and a suggested resolution. Apply factual corrections directly; ask before amendments that change scope, trade-offs, or key decisions.
3. Write the `## Validation Record` per [VALIDATE.md](../../VALIDATE.md) 5.3: date, `git rev-parse --short HEAD`, and the body fingerprint from `python3 agentic/scripts/agentic-lint.py fingerprint docs/proposals/<name>.md`, computed after the last amendment.
4. Run `python3 agentic/scripts/agentic-lint.py check --only proposals,validation` and confirm the proposal reports no errors and no stale validation.
5. Commit the amended proposal only when the user asks.
