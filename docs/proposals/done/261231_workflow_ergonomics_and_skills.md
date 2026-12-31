# Architecture Proposal: Workflow Ergonomics, Links, Skills, and Style Rules

> **Note:** This proposal follows the workflow defined in [PROPOSAL.md](../../../PROPOSAL.md).

- **Author:** Alexey Sudachan & Antigravity
- **Created:** 2026-12-31
- **Status:** implemented
- **Implemented:** 2026-12-31

## 1. Summary

Standardize relative Markdown links to file-relative paths across templates and workflows, define post-validation commit behavior in `VALIDATE.md`, refine overly rigid rules in `WORKFLOW.md` and `STYLE.md`, slim all existing `skills/*/SKILL.md` wrappers to eliminate duplicated checklists, and add missing `revision` and `request` skills.

## 2. Motivation

- `templates/plan.md`, `templates/proposal.md`, `templates/sketch.md`, `WORKFLOW.md:191`, `PROPOSAL.md:17`, and `SKETCH.md:31` require repo-root-relative links (`agentic/PROPOSAL.md`), which fail in GitHub, VS Code, and JetBrains IDEs and contradict `ARTICLE.md:33` and `GHIDRA.md:133`.
- `VALIDATE.md` does not state whether to commit amended proposals and `Validation Record` entries, while `skills/validate/SKILL.md:25` contradicts `PROPOSAL.md:139` and leaves dirty files entering `WORKFLOW.md` Phase 0.
- `skills/*/SKILL.md` files paraphrase entire multi-phase workflows already required to be read in full, wasting context tokens and risking drift. Meanwhile `REVISION.md` and `REQUEST.md` have no skills at all.
- Strict test-first in `WORKFLOW.md` Phase 3, undifferentiated 2-attempt counting in Phase 4.5, unhandled `Base Commit` rewrites in Phase 5.1, an imprecise worktree note, and an undifferentiated 25-word cap in `STYLE.md` create avoidable friction during real implementation.

## 3. Current Architecture

- `templates/{plan,proposal,sketch}.md` carry `<!-- Link base: write relative links with the repository root as the base. -->` and root-relative links.
- Ten skill directories exist under `skills/` (`article`, `deepdive`, `ghidra`, `implement`, `presentation`, `proposal`, `re-architect`, `review`, `sketch`, `validate`), each ~20–26 lines with duplicated phase checklists.
- `AGENTS.md` Routing & Skills table marks `REVISION.md` and `REQUEST.md` with `—` in the Skill column.
- `STYLE.md` lists formatting prose targets and hard structural rules (`doc-links`, `C4*` ban) in one flat list.

## 4. Proposed Changes

### Link conventions
- Switch `templates/plan.md`, `templates/proposal.md`, `templates/sketch.md`, `WORKFLOW.md`, `PROPOSAL.md`, and `SKETCH.md` to standard **file-relative** Markdown links (`../agentic/WORKFLOW.md` for `project/PLAN_*.md`, `../../agentic/PROPOSAL.md` for `docs/proposals/<name>.md`, `../agentic/SKETCH.md` for `docs/SKETCH.md`).
- Note in `WORKFLOW.md` Phase 6 that moving an implemented proposal into `docs/proposals/done/` adjusts its relative depth by one directory (`../../` → `../../../`).

### Workflow and style refinements
- **`VALIDATE.md`:** Add Phase 5.4 **Commit Validated Proposal** instructing the agent to commit the amended proposal and `Validation Record` (after user confirmation when amendments were made) before starting `WORKFLOW.md` Phase 0 so the worktree stays clean.
- **`WORKFLOW.md`:**
  - Clarify Plan Lifecycle worktree behavior: `project/` is local and untracked, so each Git worktree keeps its own `project/` directory unless symlinked.
  - Refine Phase 3 test ordering: keep test-first as the default for bug fixes and stable contracts; allow writing Triad tests alongside implementation within the same task (before Phase 4 verification) for exploratory API design, refactors, or FFI/hardware boundaries.
  - Clarify Phase 4.5 Circuit Breaker: count 2 consecutive failed fix attempts on the same root cause / failing check (resolving one failure and hitting a distinct follow-up lint check starts a fresh count for the new cause).
  - Clarify Phase 5.1 `Base Commit` after rebase or merge: if branch history was rewritten or merged from upstream, update `Base Commit` (or diff from `git merge-base`) and record the adjustment in `Discovered Gotchas & Constraints`.
- **`STYLE.md`:** Split rules into **Hard Rules** (machine-checkable: no proposal links in `docs/` or `README.md`, cite commits by short hash, no Mermaid `C4*` diagrams) and **Style Guidelines** (ASD-STE100 clarity targets: active voice, present tense, consistent terms, concise sentences targeting <= 25 words without sacrificing technical precision).

### Thin skills and missing skills
- Slim all 10 existing `skills/*/SKILL.md` files to ~10–14 lines: YAML frontmatter (`name`, `description`), heading, canonical workflow link(s), and only non-duplicated entry guards (never repeating phase-by-phase checklists).
- Add `skills/revision/SKILL.md` (`REVISION.md`) and `skills/request/SKILL.md` (`REQUEST.md`).
- Register `revision` and `request` in `AGENTS.md` Routing & Skills table.

## 5. Trade-offs

### Benefits
- Markdown links in plans, proposals, and sketches become clickable in GitHub, CLion, VS Code, and local editors.
- Eliminates checklist duplication between `skills/*/SKILL.md` and canonical `*.md` workflows, saving context tokens and preventing drift.
- Completes skill coverage across all 12 user-facing workflows.
- Reduces false `blocked` stops and dirty-worktree friction during implementation.

### Costs and Risks
- Archiving a proposal to `docs/proposals/done/` requires adjusting file-relative links if any point outside `docs/proposals/`. Mitigation: explicitly noted in `WORKFLOW.md` Phase 6.
- Existing `test_agentic_lint.py` (`TestTemplatesMatchLinter`) checks template headings and header fields; updating links in templates must keep `WORKFLOW.md` in line 1 of `templates/plan.md`.

### Alternatives Considered
- **Keep detailed phase checklists in `SKILL.md`:** Rejected because `SKILL.md` already directs the agent to read the full workflow file, making duplicated phase lists pure drift surface.

## 6. Implementation Plan

Execute via `agentic/WORKFLOW.md` (Standard change plan in `project/PLAN_workflow_ergonomics_and_skills.md`, High-Risk Category: `public-api`).

1. **Task 1: Standardize file-relative links in templates and lifecycle workflows**
   - **Goal:** Switch templates and `WORKFLOW.md`/`PROPOSAL.md`/`SKETCH.md` from repo-root-relative links to file-relative Markdown links.
   - **Files to touch:** `templates/plan.md`, `templates/proposal.md`, `templates/sketch.md`, `WORKFLOW.md`, `PROPOSAL.md`, `SKETCH.md`.
   - **Approach:** Update links and link-base comments in all three templates; update link instructions in `WORKFLOW.md`, `PROPOSAL.md`, `SKETCH.md`; add the Phase 6 archive-depth note in `WORKFLOW.md`.
   - **Tips and hints:** Keep `WORKFLOW.md` in the first non-empty line of `templates/plan.md` so `agentic-lint.py` and `TestTemplatesMatchLinter` pass.
   - **References:** `templates/plan.md`, `templates/proposal.md`, `templates/sketch.md`, `ARTICLE.md:33`.

2. **Task 2: Refine `VALIDATE.md`, `WORKFLOW.md`, and `STYLE.md`**
   - **Goal:** Add Phase 5.4 commit step to `VALIDATE.md`, apply the four pragmatic clarifications to `WORKFLOW.md`, and split `STYLE.md` into Hard Rules and Style Guidelines.
   - **Files to touch:** `VALIDATE.md`, `WORKFLOW.md`, `STYLE.md`.
   - **Approach:** Add `### 5.4 Commit Validated Proposal` to `VALIDATE.md` (and check Completion Criteria). Update `WORKFLOW.md` Plan Lifecycle (worktrees), Phase 3 (test-first exceptions), Phase 4.5 (per-root-cause circuit breaker), and Phase 5.1 (`Base Commit` after rebase/merge). Restructure `STYLE.md` into `## Hard Rules` and `## Style Guidelines` while keeping `## References in Documentation` clear.
   - **Tips and hints:** Keep section anchors referenced elsewhere (e.g., `References in Documentation`) intact.
   - **References:** `VALIDATE.md:130-185`, `WORKFLOW.md:95-330`, `STYLE.md`.

3. **Task 3: Slim all `skills/*/SKILL.md` files and add `revision` and `request` skills**
   - **Goal:** Convert all 10 existing skills into thin entrypoints, create `skills/revision/SKILL.md` and `skills/request/SKILL.md`, and register both in `AGENTS.md`.
   - **Files to touch:** `skills/article/SKILL.md`, `skills/deepdive/SKILL.md`, `skills/ghidra/SKILL.md`, `skills/implement/SKILL.md`, `skills/presentation/SKILL.md`, `skills/proposal/SKILL.md`, `skills/re-architect/SKILL.md`, `skills/review/SKILL.md`, `skills/sketch/SKILL.md`, `skills/validate/SKILL.md`, `skills/revision/SKILL.md`, `skills/request/SKILL.md`, `AGENTS.md`.
   - **Approach:** Keep accurate YAML frontmatter (`name`, `description`) in every `SKILL.md` so agent discovery stays crisp; replace duplicated multi-phase checklists with a concise pointer to the canonical workflow and essential guardrails (e.g., read `docs/NOTES.md`, never commit `project/`). Add `revision` and `request` skills and update `AGENTS.md` Routing & Skills table.
   - **Tips and hints:** Verify every relative link inside all 12 `skills/*/SKILL.md` resolves cleanly to an existing file in `agentic/`.
   - **References:** `AGENTS.md:20-38`, `REVISION.md`, `REQUEST.md`.

## 7. Implementation Guidance

- **Approach rationale:** Keeping canonical workflow rules in one place (`*.md`) and making skills thin pointers reduces context bloat and eliminates double-maintenance.
- **Prerequisites:** Familiarity with `templates/*.md`, `scripts/tests/test_agentic_lint.py` (`TestTemplatesMatchLinter`), and all `skills/*/SKILL.md` frontmatter conventions.
- **Tips and hints:** Run `just -f Justfile test` after Task 1 and Task 3 to ensure template checks and `link-skills.py` tests stay green.
- **Reference material:**
  - `scripts/tests/test_agentic_lint.py` — template parity tests.
  - `scripts/link-skills.py` — skill discovery (`skill_dir / "SKILL.md"`).

## 8. Testing Strategy

- **Unit and regression tests:**
  - Run `just -f Justfile test` (all 4 suites, including `TestTemplatesMatchLinter` and `test_link_skills.py`).
  - Run `python3 scripts/agentic-lint.py check --root . --strict`.
- **Structural checks:**
  - Verify zero occurrences of `"repository root as the base"` remain outside historical archived proposals.
  - Verify all 12 `skills/*/SKILL.md` files have valid YAML frontmatter (`name`, `description`), valid relative links, and concise thin format (<= 18 lines).
  - Verify `AGENTS.md` links every skill in `skills/`.

## 9. Open Questions

None.

## Validation Record

- **Validated:** 2026-12-31 @ `2f06092` (body `sha256:2d3645bcf701`)
- **Findings:** 0 critical, 0 warning, 0 note — validated clean (all referenced files, line anchors, `TestTemplatesMatchLinter` invariants, and skill list verified).
