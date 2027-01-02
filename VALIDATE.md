# VALIDATE.md

This document defines the workflow for validating an architecture change proposal against the existing codebase and documentation.
Validation verifies that a proposal is factually correct, internally consistent, and implementable before any code is written.
Its purpose is to find pitfalls, internal conflicts, and high-risk changes early — while they are still cheap to fix.

Validation never modifies code. It produces findings and, when the user agrees, amendments to the proposal file.

## When Validation Runs

- The user explicitly asks to validate a proposal.
- A proposal is about to transition into implementation planning (`project/PLAN_<name>.md`) and has no validation record yet.
- A proposal is about to enter implementation planning, and commits modified the proposal or affected codebase files after its last recorded validation commit.
- A proposal has been significantly amended and previously validated findings may be stale.

---

## Phase 1 — Intake

### 1.1 Identify the Target Proposal

Determine which proposal file in `docs/proposals/` to validate.
If the user did not name one and multiple proposals exist, ask the user to choose.
Read the entire proposal document, including diagrams and front matter.

### 1.2 Establish the Validation Baseline

Read the materials the proposal claims as its context:
- `docs/ARCHITECTURE.md` (if present).
- `docs/TESTING_NOTES.md` (if present).
- `docs/NOTES.md` (if present).
- The language-specific architecture guide `agentic/lang/<lang>/<LANG>_ARCHITECT.md` and `agentic/lang/<lang>/notes/`.
- Other active proposals in `docs/proposals/`.
- The source files, modules, and interfaces the proposal touches.

Do not ask the user questions that the codebase can answer.

---

## Phase 2 — Factual Verification

Verify every factual claim the proposal makes about the current system. For each claim, locate the evidence in the codebase or record the discrepancy.

Check at minimum:

- **Existence:** Every file, module, type, function, config key, and interface the proposal references actually exists at the stated path.
- **Accuracy of the Current Architecture section:** The described data flows, ownership, concurrency model, and invariants match what the code actually does — not what the names suggest.
- **File impact lists:** The "Files to touch" entries in the Implementation Plan are complete. Search the codebase for additional dependents (imports, callers, config consumers, build files) that the proposal missed.
- **Feasibility of technical steps:** Each implementation step is possible with the project's actual toolchain, dependency versions, and platform constraints. Flag steps that assume APIs, language features, or libraries the project does not have. When runtime feasibility depends on unverified OS/kernel features, closed-source SDK behavior, network conditions, or performance limits that static code reading cannot prove, record an empirical gap (`critical` if it blocks core design, `warning` otherwise) and recommend running [RESEARCH.md](RESEARCH.md) (`/research`) before proceeding.
- **Reference validity:** Documentation references in the proposal (internal docs, source anchors, external links) exist and say what the proposal claims they say, to the extent verifiable locally.

Record each discrepancy as a finding. Do not fix anything in this phase.

---

## Phase 3 — Internal Conflict Analysis

Check the proposal against itself and against its surroundings:

### 3.1 Self-consistency

- **Section alignment:** Proposed Changes (Section 4), Trade-offs (Section 5), Implementation Plan (Section 6), and Testing Strategy (Section 8) must tell one coherent story. Flag cases where the plan implements something Section 4 never mentions, or where a stated cost has no mitigation anywhere.
- **Invariant coherence:** Invariants the proposal introduces must not contradict invariants it keeps. Flag contradictions and unhandled interactions.
- **Ordering:** Implementation tasks must be executable in their stated order. Flag steps that depend on results of later steps.

### 3.2 Conflicts with other proposals and in-flight work

- Read the other active proposals in `docs/proposals/`. Flag overlapping changes to the same files, types, or invariants — especially where two proposals make incompatible assumptions about the same component.
- Check `project/` for `PLAN_*.md` files in progress. Flag collisions between the proposal and work already underway.

### 3.3 Conflicts with project constraints

- Check the proposal against the Non-Negotiable Rules in `agentic/AGENTS.md` (compile-time invariants, explicit module boundaries, testing requirements) and against the project rules in `docs/NOTES.md` (if present).
- Check consistency with `docs/ARCHITECTURE.md`: if the proposal silently contradicts the documented architecture without stating it as a deliberate change, flag it.

---

## Phase 4 — Risk Analysis

### 4.1 Classify High-Risk Changes

Evaluate the proposal against the High-Risk Categories in `agentic/WORKFLOW.md` (concurrency or shared state, public API or interface, database schema or migration, and any others defined there). For each triggered category:
- Confirm the proposal acknowledges the risk and provides mitigation or testing coverage.
- Flag triggered categories the proposal does not mention.

### 4.2 Identify Hidden Pitfalls

Actively look for failure modes the proposal does not discuss:

- **Concurrency hazards:** Races, deadlocks, lock ordering inversions, torn state during transition.
- **Migration hazards:** What happens to existing data, state, or configuration written by the old architecture. Flag missing migration or rollback paths.
- **Partial failure:** What breaks if implementation stops midway through a phase — does the system remain coherent after each individual task?
- **Operational impact:** Behavior changes visible to operators, users, or external systems that the proposal does not mention.
- **Silent breakage:** Code outside the stated scope that depends on the changed behavior (found via search, not assumption).
- **Test gaps:** Acceptance criteria that no planned test actually verifies.

### 4.3 Assess Implementer Risk

Given the guidance requirements of `agentic/PROPOSAL.md`, check whether an implementer without the author's context could go wrong:
- Steps where a wrong-but-plausible interpretation exists.
- Missing prerequisites or references for non-obvious techniques.
- Ambiguous acceptance criteria that two reasonable implementers would judge differently.

---

## Phase 5 — Report and Iterate

### 5.1 Produce the Validation Report

Present findings to the user as a structured list. For each finding:
- **Severity:** `critical` (blocks implementation — factual error, internal contradiction, unmitigated high risk) / `warning` (pitfall or gap that should be addressed) / `note` (minor improvement).
- **Location:** The proposal section and the codebase evidence.
- **Description:** What is wrong and why.
- **Suggested resolution:** How the proposal could be amended.

Order findings by severity. If there are no findings, state that the proposal validates clean and say what was checked.

### 5.2 Amend the Proposal

If the user asks to resolve findings, amend the proposal file in place per the amendment rules in `agentic/PROPOSAL.md`.
Present each amendment for user confirmation when it changes scope, trade-offs, or key decisions; apply purely factual corrections directly.

### 5.3 Record Validation

After validation completes and approved amendments are applied, record the outcome in a `## Validation Record` section at the end of the proposal.
Replace the section on re-validation. Do not keep older records.

```markdown
## Validation Record

- **Validated:** <YYYY-MM-DD> @ `<short_hash>` (body `sha256:<fingerprint>`)
- **Findings:** <N> critical, <N> warning, <N> note — <resolved / open summary>
  - `critical` (#1): <what was found and how the proposal was amended>
```

- `<short_hash>` is `git rev-parse --short HEAD` when validation ran. It marks the codebase state the proposal was checked against.
- `<fingerprint>` identifies the validated proposal text. Compute it after the last amendment with `python3 agentic/scripts/agentic-lint.py fingerprint docs/proposals/<name>.md`. The fingerprint ignores the Validation Record section itself.
- Move findings that remain open into Open Questions, marked `blocking` or `non-blocking`.

`agentic-lint.py check` reads this record. It reports a stale validation when the proposal text no longer matches the fingerprint, or when commits after `<short_hash>` changed files the proposal references.

### 5.4 Commit Validated Proposal

Before transitioning to `agentic/WORKFLOW.md` Phase 0, commit the updated proposal and its `Validation Record` (after user confirmation if scope or trade-offs changed) so implementation starts on a clean worktree:
```bash
git add docs/proposals/<name>.md
git commit -m "Validate architecture proposal: <name>"
```
Verify `python3 agentic/scripts/agentic-lint.py check --only proposals,validation` reports zero errors and zero staleness warnings. Do not push unless the user asks.

---

## Validation Summary

```text
User requests validation of docs/proposals/<name>.md
      │
      ▼
┌─────────────────────────────────────────┐
│ Phase 1: Intake                         │  ← Read proposal + baseline materials
└────────────────────┬────────────────────┘
                     ▼
┌─────────────────────────────────────────┐
│ Phase 2: Factual Verification           │  ← Verify claims against codebase
└────────────────────┬────────────────────┘
                     ▼
┌─────────────────────────────────────────┐
│ Phase 3: Internal Conflict Analysis     │  ← Self-consistency, other proposals,
└────────────────────┬────────────────────┘    project constraints
                     ▼
┌─────────────────────────────────────────┐
│ Phase 4: Risk Analysis                  │  ← High-risk categories, hidden pitfalls,
└────────────────────┬────────────────────┘    implementer risk
                     ▼
┌─────────────────────────────────────────┐ ◄──────────┐
│ Phase 5: Report and Iterate             │            │ Amend proposal
│          (findings, amendments)         │ ───────────┘ until user is satisfied
└─────────────────────────────────────────┘
```

---

## Completion Criteria

The agent's work is complete when all items are checked:

- [ ] Every file, type, and interface referenced by the proposal was verified against the codebase.
- [ ] The proposal was checked for self-consistency across all sections.
- [ ] The proposal was checked against other active proposals and in-progress plans in `project/`.
- [ ] High-risk categories were evaluated and unmitigated risks were reported.
- [ ] Hidden pitfalls (concurrency, migration, partial failure, silent breakage, test gaps) were actively searched for.
- [ ] Findings were presented to the user with severity, evidence, and suggested resolutions.
- [ ] Approved amendments were applied to the proposal file in place.
- [ ] The validation outcome (including date, validated commit hash, and body fingerprint) was recorded in the proposal.
- [ ] The validated proposal was committed (or left uncommitted only if the user explicitly requested it) and passes `agentic-lint.py check --only proposals,validation`.
