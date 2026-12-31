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

Follow the complete workflow in [WORKFLOW.md](../../WORKFLOW.md) and the language-specific workflow `agentic/lang/<lang>/<LANG>_WORKFLOW.md`.

## Quick Execution Checklist

1. Read [WORKFLOW.md](../../WORKFLOW.md) and `docs/NOTES.md` (if present) before editing any code.
2. Classify the change tier first (WORKFLOW.md Change Tiers). For a Trivial change, follow the Trivial Path: present the change, wait for explicit user confirmation, write the regression test first (Small fix), run the Fast gate, self-review, and commit once. Stop and escalate to Minor or Standard when the change outgrows the Trivial Criteria.
3. Otherwise, follow Phases 0–6 strictly:
   - **Phase 0:** Run preflight checks, record Branch and Base Commit, check `project/PLAN_*.md` (only one `active` plan per branch), and run the baseline test check.
   - **Phase 1:** When implementing a proposal, verify validation freshness against its recorded commit in [VALIDATE.md](../../VALIDATE.md) (warn and offer re-validation with the `validate` skill if stale). Classify risk and resolve blocking ambiguities.
   - **Phase 2:** Create `project/PLAN_<name>.md` from [templates/plan.md](../../templates/plan.md) referencing the proposal (transferring tasks, guidance, and acceptance criteria) and consult `docs/TESTING_NOTES.md`.
   - **Phases 3–4:** Execute tasks in order, write Triad tests before code, run the selected gate per `<LANG>_WORKFLOW.md` (circuit breaker: 2 fix attempts), and commit atomically.
   - **Phase 5:** Review the full plan diff (`<base_commit>..HEAD`) with the `review` skill and resolve findings via the shortened fix-validation cycle (circuit breaker: 2 iterations).
   - **Phase 6:** Pass the Final gate on `HEAD`, verify all acceptance criteria, archive `project/DONE_<name>.md`, move the proposal to `docs/proposals/done/<yymmdd>_<name>.md`, and sync the source sketch roadmap.
