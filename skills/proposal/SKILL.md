---
name: proposal
description: >-
  Create or amend an architecture change proposal in docs/proposals/<short_readable_name>.md
  before writing any code. Use when turning a slice of a design sketch into a concrete proposal,
  starting an architectural change directly from a proposal, or updating an active proposal.
---

# Architecture Change Proposal Skill

Follow the complete workflow in [PROPOSAL.md](../../PROPOSAL.md).

## Quick Execution Checklist

1. Read [PROPOSAL.md](../../PROPOSAL.md) before drafting any proposal.
2. Follow Phases 1–3 strictly:
   - **Phase 1:** Check `docs/ARCHITECTURE.md` (create or update via [REARCHITECT.md](../../REARCHITECT.md) if missing/stale), read `docs/NOTES.md`, relevant sketch slices (if present), and `agentic/lang/<lang>/<LANG>_ARCHITECT.md`. Answer discoverable questions via codebase exploration and ask the user only blocking questions.
   - **Phase 2:** Draft proposal terms (scope, affected components, key decisions, trade-offs, implementation approach, rationale, references) and iterate until the user explicitly agrees.
   - **Phase 3:** Write `docs/proposals/<short_readable_name>.md` from [templates/proposal.md](../../templates/proposal.md) per [STYLE.md](../../STYLE.md) (Status `created`), verify no `docs/` or `README.md` file links to it, and commit to Git.
3. Recommend validating the created proposal with the `validate` skill ([VALIDATE.md](../../VALIDATE.md)) before implementation starts.
