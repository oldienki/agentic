# PROCESS.md

This document defines the end-to-end software development process for projects using the `agentic/` framework.
It connects four core workflows into one strict lifecycle, from initial idea to verified, reviewed, and documented code.

> **Note:** All documents produced under this process follow [STYLE.md](STYLE.md).

---

## End-to-End Lifecycle

Every substantial feature or system change progresses through four stages in order:

```text
Stage 1: Design Sketch          (agentic/SKETCH.md)
   │  Shape the broad idea with the user; define goals,
   │  rough architecture, and a phased roadmap.
   ▼
Stage 2: Architecture Proposal  (agentic/PROPOSAL.md)
   │  Select one cohesive slice from the sketch; formalize
   │  design, trade-offs, guidance, and testing strategy.
   ▼
Stage 3: Proposal Validation    (agentic/VALIDATE.md)
   │  Verify claims against the live codebase, check conflicts
   │  and hidden risks, and amend the proposal until clean.
   ▼
Stage 4: Implementation         (agentic/WORKFLOW.md)
   │  Plan (Phase 2) → Execute tasks & triad tests (Phase 3) →
   │  Verify & commit per task (Phase 4) →
   │  Review changes & shortened fix-validation loop (Phase 5) →
   │  Final gate, archive plan & proposal, sync docs (Phase 6).
   ▼
Post-Implementation Sync
      Update docs/ARCHITECTURE.md (agentic/REARCHITECT.md) and
      mark the implemented slice in the sketch with commit hashes.
```

The full four-stage process is the default for new work.
A sketch is not required for small changes.
The user may also explicitly instruct the agent to start at Stage 2 ([PROPOSAL.md](PROPOSAL.md)) and skip Stage 1.
Use the Entry Points table below to select the right starting stage.

---

## Cardinality and Freshness Rules

- **Multiple sketches allowed:** A project may maintain `docs/SKETCH.md` and multiple files under `docs/sketches/*.md` concurrently.
- **Multiple proposals allowed:** Multiple `created` proposals may coexist in `docs/proposals/` while awaiting validation or implementation.
- **Only one active plan:** Only one plan in `project/PLAN_<name>.md` may hold Status `active` at a time on a branch (switching branches sets the previous plan to `paused`; see [WORKFLOW.md](WORKFLOW.md)).
- **Re-validate stale proposals before planning:** Because multiple proposals coexist and the codebase changes over time, a previously validated proposal can go stale. Before generating `project/PLAN_<name>.md` from a proposal, check whether commits changed the proposal or affected codebase files after its last recorded validation in [VALIDATE.md](VALIDATE.md). If changes occurred since validation, prompt the user to re-validate the proposal before creating the plan.

---

## Stage Responsibilities

### Stage 1 — Idea and Design Sketch (`SKETCH.md`)

- **Goal:** Explore a broad idea with the user before committing to code-level specifications.
- **Workflow:** [SKETCH.md](SKETCH.md).
- **Output:** `docs/SKETCH.md` (single project vision) or `docs/sketches/<name>.md` (multiple topics).
- **When required:** Default starting stage for new work. Optional for small changes, and skipped when the user explicitly starts at [PROPOSAL.md](PROPOSAL.md).
- **Exit gate:** The user agrees on goals, core principles, rough boundaries, and an ordered Phased Roadmap of candidate slices.

### Stage 2 — Architecture Change Proposal (`PROPOSAL.md`)

- **Goal:** Turn one cohesive slice of the sketch (or a standalone architectural change) into a concrete, self-contained specification.
- **Workflow:** [PROPOSAL.md](PROPOSAL.md).
- **Input:** Relevant slice from the sketch (if one exists) plus `docs/ARCHITECTURE.md` and the current codebase.
- **Output:** `docs/proposals/<short_readable_name>.md` with Status `created`, committed to Git.
- **Exit gate:** Every blocking question is resolved and the user approves the proposal terms.

### Stage 3 — Proposal Validation (`VALIDATE.md`)

- **Goal:** Catch factual errors, internal contradictions, cross-proposal collisions, and hidden risks before any code is written.
- **Workflow:** [VALIDATE.md](VALIDATE.md).
- **Input:** An active proposal in `docs/proposals/<short_readable_name>.md`.
- **Output:** Structured validation findings, approved amendments applied in place, and a dated validation record with the validated commit hash in the proposal.
- **Exit gate:** Zero unresolved `critical` findings remain. If subsequent commits change the proposal or affected codebase files before planning starts, re-validate before generating `project/PLAN_<name>.md`.

### Stage 4 — Implementation, Review, and Finalization (`WORKFLOW.md`)

- **Goal:** Implement the validated proposal cleanly with atomic commits, thorough tests, change review, and verified final state.
- **Workflow:** [WORKFLOW.md](WORKFLOW.md) plus the language-specific workflow `agentic/lang/<lang>/<LANG>_WORKFLOW.md`.
- **Input:** A validated proposal in `docs/proposals/` (or a direct feature/bug request for changes that skip Stages 1–3).
- **Output:** Verified commits on the target branch, archived local plan `project/DONE_<name>.md`, and archived proposal `docs/proposals/done/<yymmdd>_<name>.md`.
- **Key loops:** The per-task verify-and-commit loop (Phases 3–4) and the change review with its shortened fix-validation loop (Phase 5) are defined in [WORKFLOW.md](WORKFLOW.md). Trivial changes use the WORKFLOW.md Trivial Path instead.

### Post-Implementation Sync

After Stage 4 completes:
1. Update `docs/ARCHITECTURE.md` via Incremental Updates in [REARCHITECT.md](REARCHITECT.md) whenever modules, data flows, integrations, or invariants changed.
2. Update the source sketch (`docs/SKETCH.md` or `docs/sketches/<name>.md`) to mark the completed roadmap slice with its implementing commit hashes.
3. Optionally write human-facing documentation or release notes using [ARTICLE.md](ARTICLE.md) or [REVISION.md](REVISION.md).

---

## Entry Points and Shortcuts

The full four-stage process (`1 → 2 → 3 → 4`) is the default.
Skip Stage 1 only for small changes or when the user explicitly starts at a later stage:

| Request Type | Start At | Stages Run |
| :--- | :--- | :--- |
| New feature, subsystem, or multi-phase vision (default) | Stage 1 ([SKETCH.md](SKETCH.md)) | 1 → 2 → 3 → 4 |
| Next slice from an existing sketch | Stage 2 ([PROPOSAL.md](PROPOSAL.md)) | 2 → 3 → 4 |
| Small change, or user explicitly starts from a proposal | Stage 2 ([PROPOSAL.md](PROPOSAL.md)) | 2 → 3 → 4 |
| Existing proposal before implementation or after newer commits | Stage 3 ([VALIDATE.md](VALIDATE.md)) | 3 → 4 |
| Freshly validated proposal ready to build | Stage 4 ([WORKFLOW.md](WORKFLOW.md)) | 4 |
| Typo, docs or comment edit, or a fix of at most 10 lines in one source file (Trivial Criteria) | [WORKFLOW.md](WORKFLOW.md) Trivial Path | Trivial Path only, after user confirmation |
| Small bug fix or local refactor with no architectural change | Stage 4 ([WORKFLOW.md](WORKFLOW.md)) | 4 (Standard or Minor tier) |
| Standalone empirical R&D, benchmark, OS/network sim, or pre-proposal feasibility spike | [RESEARCH.md](RESEARCH.md) | On-demand research (standalone or before Stages 2–3) |
| Standalone code review or PR audit | [REVIEW.md](REVIEW.md) + `agentic/lang/<lang>/REVIEW.md` | Review only |

If Stages 1–3 uncover an empirical feasibility or runtime question that static codebase inspection cannot resolve, run [RESEARCH.md](RESEARCH.md) in isolated `project/research/<slug>/` scratch space and record the verdict in `docs/research/<slug>.md` before locking proposal terms.
If a Stage 4 task uncovers a requirement or constraint that changes system architecture, pause implementation and move back to Stage 2 ([PROPOSAL.md](PROPOSAL.md)) before altering architectural boundaries.

---

## Artifact Map

| Artifact | Location | Concurrency | Git-Tracked | Lifecycle | Owner Workflow |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Design Sketch | `docs/SKETCH.md` or `docs/sketches/<name>.md` | Multiple allowed | Yes | `draft` → `active` → `realized` | [SKETCH.md](SKETCH.md) |
| Architecture Proposal | `docs/proposals/<name>.md` → `docs/proposals/done/<yymmdd>_<name>.md` | Multiple allowed | Active: Yes; `done/`: Yes by default, project may exclude via `docs/NOTES.md` | `created` → `implemented` (or deleted) | [PROPOSAL.md](PROPOSAL.md), [VALIDATE.md](VALIDATE.md), [WORKFLOW.md](WORKFLOW.md) |
| Execution Plan | `project/PLAN_<name>.md` → `project/DONE_<name>.md` | One `active` per branch | No (local-only) | `active` / `blocked` / `paused` / `stale` → `completed` | [WORKFLOW.md](WORKFLOW.md) |
| Current Architecture | `docs/ARCHITECTURE.md` | Single | Yes | Living ground truth | [REARCHITECT.md](REARCHITECT.md) |
| Testing Notes | `docs/TESTING_NOTES.md` | Single (+ linked docs) | Yes | Living testing reference | Project / [WORKFLOW.md](WORKFLOW.md) |
| Project Notes | `docs/NOTES.md` | Single | Yes | Living project-specific engineering constraints | Project / [AGENTS.md](AGENTS.md) |
| Research Report | `docs/research/<slug>.md` | Multiple allowed | Yes | `active` → `concluded` / `superseded` | [RESEARCH.md](RESEARCH.md) |
| Research Scratch | `project/research/<slug>/` | Multiple allowed | No (local-only) | Isolated per experiment; clean up after report | [RESEARCH.md](RESEARCH.md) |
| Review Reports | `project/reviews/<review_name>/` (`REVIEW_PLAN.md`, `INTERMEDIATE_REVIEW.md`, `FINAL_REVIEW.md`) | Per review pass | No (local audit trail) | Created per review pass | [REVIEW.md](REVIEW.md) + `agentic/lang/<lang>/REVIEW.md` |

> **Reference rule:** Documents in `docs/` and `README.md` never link to proposals (see [STYLE.md](STYLE.md), References in Documentation).

### Project Reference Documents (`STYLE.md`)

Maintain these three AI-oriented documents under `docs/` using [STYLE.md](STYLE.md):

- **`docs/ARCHITECTURE.md`:** Current implemented system structure, data flows, trust boundaries, invariants, and architectural debt. Generate and update incrementally via [REARCHITECT.md](REARCHITECT.md).
- **`docs/TESTING_NOTES.md`:** Complete testing reference for agents: test tiers, runner commands, required environment or topology, timing expectations, and links to additional testing documents. Consult it when designing proposal tests, drafting plans, and running the Final gate.
- **`docs/NOTES.md`:** Project-specific engineering constraints, domain quirks, toolchain or platform rules, and overrides to generic defaults that agents must honor when designing and writing code. Keep `docs/NOTES.md` focused on durable constraints; do not duplicate `docs/ARCHITECTURE.md` or record temporary task logs there.

For human-facing explanations and topic guides, use [ARTICLE.md](ARTICLE.md) (`docs/articles/<slug>.md` or `docs/<slug>.md`) instead of `STYLE.md`.

---

## Process Flow Diagram

```mermaid
flowchart TD
    IDEA[User Idea] --> S1[Stage 1: SKETCH.md]
    S1 <-->|Discuss and refine| USER1[User Review]
    S1 -->|Select slice| S2[Stage 2: PROPOSAL.md]
    S2 <-->|Iterate terms| USER2[User Approval]
    S2 --> S3[Stage 3: VALIDATE.md]
    S3 -->|Findings| S2
    S3 -->|Clean| S4P2[Stage 4: WORKFLOW.md Phases 0-2 Plan]
    S4P2 --> S4P34[Phases 3-4: Task, Triad Tests, Verify, Commit]
    S4P34 -->|Next task| S4P34
    S4P34 -->|All tasks done| S4P5[Phase 5: Change Review]
    S4P5 -->|Findings| S4FIX[Shortened Fix-Validation Loop]
    S4FIX -->|Scoped re-review, max 2 loops| S4P5
    S4P5 -->|Approved| S4P6[Phase 6: Final Gate and Archive]
    S4P6 --> SYNC[Update ARCHITECTURE.md and Sketch Roadmap]
```
