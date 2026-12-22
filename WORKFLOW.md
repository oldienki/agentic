# WORKFLOW.md

This document defines the strict workflow for implementing features, bug fixes, and refactors in this project.
Every change must follow these phases in order to ensure quality, avoid infinite loops, and maintain a clean history.

## Plan File Location

Plan files live in the `project/` directory at the repository root.
Git must not track plan files. Plan files exist only on the local machine.
Users exclude `project/` through a global ignore file, such as `~/.config/git/ignore`.
Fresh-context sessions rely on these local files for context recovery.

## Language Notes

The `agentic/<lang>/notes/` directory stores durable, language-specific learnings captured during development: conventions, toolchain gotchas, and reusable patterns that outlive any single plan.
Create the `notes/` directory inside the relevant language folder when writing the first note. Give each note a short `snake_case` filename.
Consult these notes during Phase 1 triage and Phase 2 plan drafting.
When Phase 3–4 work exposes a reusable, language-level fact (not a project-specific detail), record it in `agentic/<lang>/notes/` in addition to the plan's Discovered Gotchas & Constraints.

## Change Tiers

Classify each request before Phase 1.

- **Minor change:** Touches one file, changes at most 50 lines measured as insertions plus deletions in `git diff --stat`, and matches no High-Risk Category. Uses a reduced plan with only Summary and Task List. Phases 3 and 4 still apply in full.
- **Standard change:** Everything else. Follows all phases with the complete plan structure.

### Risk Override

A change matches a High-Risk Category when it touches:
- Security controls or authentication.
- A public API or public interface.
- A database schema or a data migration.
- Concurrency, shared state, or locking.
- Deployment configuration or infrastructure.

A High-Risk Category change always uses the Standard change plan, even when it touches one file and changes fewer than 50 lines.
Record the matched category in the plan's Feature Summary.

---

## Plan Lifecycle

Each plan has exactly one state:

- **active:** The agent or the user is currently working the plan.
- **blocked:** The circuit breaker stopped the plan. It resumes only after the user provides guidance.
- **paused:** The user set the plan aside to work on a different plan or branch. It resumes when the user selects it again.
- **completed:** All execution tasks are `[x]` and all acceptance criteria pass. Phase 5 archives it.
- **stale:** No task in the plan changed status in the last 14 days. Phase 0 asks the user to resume, pause, or discard it.

Each plan records this metadata directly below the Workflow Reference blockquote:
- **Branch:** The Git branch the plan targets.
- **Owner:** The user or agent session driving the plan.
- **Status:** One of the five plan states above.
- **Risk Tier:** `normal`, or `high:<category>` naming the matched High-Risk Category.
- **Verification Tier:** The minimum gate any task in the plan may use: `dependency` when the plan contains a High-Risk Category task, otherwise `fast`. Section 4.0 raises the gate for individual tasks as required; it never lowers a task below this minimum. See Verification Gates.
- **Last Update:** ISO 8601 timestamp of the most recent Execution Log change.

Only one plan may hold Status `active` per branch. A plan on another branch never blocks work on the current branch. This rule is branch-scoped: with Git worktrees, plans on branches checked out in other worktrees do not block the current branch either.

When the circuit breaker sets a task to `blocked`, set the plan's Status to `blocked` as well. When the user provides guidance and the task resumes, return the plan's Status to `active`.

If the user switches branches while a plan is `active`, set that plan's Status to `paused`. If a plan's recorded Branch no longer exists because it was deleted or merged, ask the user to discard the plan or re-target it to a new branch.

---

## Verification Gates

Phase 4 selects one of three gates for each task:

- **Fast gate:** Formatter, tests for the affected package, and lint for the affected package.
- **Dependency gate:** Fast gate checks, plus checks for shared API, manifest, dependency, or cross-package impact.
- **Final gate:** Complete workspace or project checks, plus explicit verification of every acceptance criterion.

Phase 4 and the language-specific workflow files define which change types select each gate.
Phase 5 always runs the Final gate before archiving a plan.

If `docs/TESTING_NOTES.md` exists at the repository root, consult it during Phase 2 test planning and before any Final gate that includes e2e coverage. It documents how to run the project's existing end-to-end testing infrastructure; prefer those documented commands and suites over ad-hoc harnesses, and record e2e results in the plan's Final Verification section.

---

## Writing Style Standard

> **Note:** All plans and documentation under this workflow follow [STYLE.md](STYLE.md).

---

## Phase 0 — Preflight and Context Recovery

Before starting any new work, run these checks in order:

1. **Repository check:** Confirm the current directory is inside a Git repository. Stop and ask the user if it is not.
2. **Branch check:** Record the current branch name in the plan's Branch field.
3. **Worktree check:** Run `git status --porcelain`. If it reports changes, record each changed file in the Discovered Gotchas & Constraints section as a pre-existing change before making any edit. Never attribute a pre-existing change to a new task, and never stage a pre-existing change as part of a task commit.
4. **Plan check:** List the `project/` directory for `PLAN_*.md` files, then apply the first matching rule:
   - A plan with Status `active` and a Branch matching the current branch: resume it from its last incomplete task.
   - A plan with a Branch that does not match the current branch: leave it untouched. It never blocks work on the current branch.
   - A plan with Status `blocked`: ask the user for guidance before resuming it.
   - A plan with Status `paused`: ask the user whether to resume it or start a new plan.
   - A plan with a Last Update more than 14 days old: set its Status to `stale` and ask the user to resume, pause, or discard it.
   - No matching plan exists: proceed to Phase 1 to start a new plan.
5. **Baseline check:** When the new or resumed work touches executable code, run the project's test suite once before the first edit. Record any failure present before the first edit in the plan's Discovered Gotchas & Constraints as a Baseline failure. A Baseline failure never counts against the circuit-breaker limit in Phase 4.5.

Do not create a new plan on a branch that already has a plan with Status `active`.

---

## Phase 1 — Triage and Handle Ambiguity

Before writing any code, the agent must:

- **Classify risk.** Check the request against the High-Risk Categories in Change Tiers. Record the matched category, or `normal` if none matches.
- **Identify blocking ambiguities.** A blocking ambiguity is a requirement gap that changes the feature's scope, acceptance criteria, or public interface depending on its answer.
- **Identify safe assumptions.** A safe assumption is a reasonable default that changes neither scope, acceptance criteria, nor public interface. Record it in the plan instead of asking the user.
- **Identify discoverable questions.** A discoverable question has an answer available in the codebase, existing documentation, or version control history. Answer it through exploration instead of asking the user.
- **Consult language notes.** Review `agentic/<lang>/notes/` (if present) for durable conventions, toolchain gotchas, and patterns relevant to the request.
- **Identify design issues** — potential architectural concerns, performance implications, security risks, or maintainability problems.
- **Propose improvements** — suggest better alternatives, simpler approaches, or critical consequences the user may not have considered.
- **Ask the user** to resolve every blocking ambiguity and to choose between proposed options.

Do **not** proceed to planning until every blocking ambiguity is resolved.
Record every resolved clarification, safe assumption, and decision in the plan's Feature Summary and Scope sections.
Fresh-context sessions rely on this record.

---

## Phase 2 — Create a Single Plan File

Create a single plan and tracking file in the `project/` directory at the repository root.

- **Naming convention:** `PLAN_<short_readable_name>.md`
  - Example: `PLAN_analytics_integration.md`
- **Workflow Reference:** The file MUST start with a blockquote linking back to this document:
  `> **Note:** This plan is executed according to the strict workflow rules defined in [WORKFLOW.md](agentic/WORKFLOW.md).`
- **Link base:** Write relative links in plan files with the repository root as the base.
- **Plan metadata:** Directly below the Workflow Reference blockquote, record the Plan Lifecycle metadata: Branch, Owner, Status, Risk Tier, Verification Tier, and Last Update.
- A **Standard change** plan file must contain the following sections:
  1. **Feature Summary:** One-paragraph description of what is being built.
  2. **Scope:** What is included and explicitly excluded. 
  3. **Architecture & Technical Blueprint:** High-level architectural decisions, data structures, type signatures, and module boundaries. Must provide enough detail for a fresh AI session to understand the overall design without prior chat context. 
  4. **Testing Strategy:** Required test coverage (Happy path, Edge cases, Failure modes, Property/Snapshot tests if applicable). If `docs/TESTING_NOTES.md` exists at the repository root, read it and plan end-to-end coverage on the existing e2e infrastructure it documents (runner scripts, suites, topology, timing expectations); reference the specific e2e test files or suites the plan extends or adds. 
  5. **Execution Tasks:** Ordered list of tasks with detailed specifications and tracking logs (see Phase 3). 
  6. **Dependencies:** Packages, modules, or external systems affected. 
  7. **Acceptance Criteria:** How to know the feature is complete (including passing test criteria). 
  8. **Discovered Gotchas & Constraints:** A running log of unexpected build/toolchain constraints, architectural rules, or unwritten project conventions discovered during execution.
- A **Minor change** plan file contains only:
  1. **Feature Summary:** One-paragraph description of what is being built, including the plan metadata.
  2. **Execution Tasks:** The task list from Phase 3. State the Triad Test Plan inside each task's Technical Details & Contracts field instead of writing a separate Testing Strategy section.
  A Minor change plan omits the standalone Architecture & Technical Blueprint, Testing Strategy, Dependencies, Acceptance Criteria, and Discovered Gotchas & Constraints sections. It never omits the Triad Test Plan itself.
- A High-Risk Category always uses the Standard change plan sections, regardless of file count or line count.
- Keep plans compact enough to survive context resets. Split a plan that exceeds roughly ten tasks into multiple plans, one per independently committable unit.

After Phase 2, each task's Specification is fixed.
Amend it only in place, with a dated note describing the deviation.
Changes to the plan's scope or acceptance criteria require explicit user re-approval.
Implementation refinements and constraints discovered during Phase 3 may update a task's Technical Details & Contracts when the plan records the reason and date. See Specification-Change Categories in Phase 3.

---

## Phase 3 — Execute Tasks, Write Triad Tests, and Track Inline

For each task in the `PLAN_<name>.md` file, execute the work and immediately update the file inline.

Execute tasks in list order.
Reorder only when tasks are independent, and record the reordering in the Execution Log.
Do not skip a task without explicit user direction.

Write the tests from the Triad Test Plan before writing the implementation code.

To ensure resilience against context window resets ("fresh context problem"), every task MUST be split into a Specification (defined during Phase 2) and an Execution Log (filled during Phases 3–4).

Each item in the "Execution Tasks" section must use this format:

```markdown
- [ ] **Task <N>: <Short description>**
  - **Specification (Defined in Phase 2):**
    - **Goal:** Clear definition of what needs to be accomplished and why.
    - **Files to touch:** List of files created or modified.
    - **Technical Details & Contracts:** Data structures, API signatures, and core algorithms.
    - **Triad Test Plan:** Specific happy path, edge case, and negative test scenarios to write.
  - **Execution Log (Updated in Phases 3-4):**
    - **Status:** `pending` | `in_progress` | `completed` | `blocked` | `skipped`
    - **Date:** ISO 8601 timestamp of completion.
    - **Changes & Decisions:** Key technical decisions, trade-offs, and deviations from specification.
    - **Exposed APIs & Artifacts:** New public types, functions, modules, or interfaces added (serves as reference for subsequent tasks in fresh context).
    - **Verification:** Test and lint results.
```

When a task is completed, change `[ ]` to `[x]`, update the status, and document the changes. Record decisions, artifact names, and verification outcomes in the Execution Log — not full diffs or raw test output.

Status rules:
- Only the circuit breaker may set `blocked`. A `blocked` task resumes when the user provides guidance.
- Only the user may direct a task to `skipped`.

### Specification-Change Categories

Phase 3 work reveals four kinds of change to a task's Specification. Record every instance in the Execution Log's Changes & Decisions field with the date.

- **Implementation refinement:** A change to how the task meets its existing goal. Update the Specification in place. No user approval required.
- **Discovered constraint:** A build, toolchain, or dependency limit found during implementation. Record it in Discovered Gotchas & Constraints and adjust the Technical Details & Contracts. No user approval required.
- **Acceptance-criterion change:** A change to how the plan verifies success. Requires explicit user approval before the task continues.
- **Scope change:** A change to what the plan includes or excludes. Requires explicit user approval before the task continues.

### The Testing Triad Mandate

Every task that changes executable code MUST include automated tests covering:
- **Happy Path:** Expected successful execution under standard conditions.
- **Edge Cases:** Boundary values, empty inputs, maximum capacity limits, unusual unicode, etc.
- **Negative Cases:** Invalid inputs, missing dependencies, I/O failures, expected Err or Panic states.

Apply each category when it fits the task's domain. Map integration checks, security checks, migration checks, and property tests to Edge Cases or Negative Cases when the task touches integration points, security controls, data migrations, or invariant-heavy logic.

A task that changes only documentation, comments, or non-executable configuration is exempt from the Testing Triad Mandate.
Record every exemption in the Execution Log's Verification field with the reason.
A High-Risk Category task is never exempt.

---

## Phase 4 — Verify & Commit After Every Task

Every task **must** end with verification. No task is considered complete until all checks pass.

The exact commands for formatting, tests, and lint are language-specific. Read the workflow file for the project's language before running Phase 4:

| Language | Language-Specific Workflow File |
| :--- | :--- |
| Rust | [rust/RUST_WORKFLOW.md](rust/RUST_WORKFLOW.md) |
| Go | [go/GO_WORKFLOW.md](go/GO_WORKFLOW.md) |
| Python | [python/PYTHON_WORKFLOW.md](python/PYTHON_WORKFLOW.md) |
| F# | [fs/FS_WORKFLOW.md](fs/FS_WORKFLOW.md) |
| Bash | [bash/BASH_WORKFLOW.md](bash/BASH_WORKFLOW.md) |

If the project's language has no dedicated workflow file, ask the user for the exact format, test, lint, and dependency-check commands before proceeding with Phase 4.

### 4.0 Select the Verification Gate

Select the gate before running any check:
- **Fast gate:** The task touches files inside one package or crate only, and changes no shared API, manifest, or dependency.
- **Dependency gate:** The task changes a shared API, a manifest, a dependency version, or a file more than one package imports.
- **Final gate:** The task is the last task in the plan, or the change is codebase-wide.

A High-Risk Category task always uses at least the Dependency gate.
Record the selected gate in the Execution Log's Verification field.

### 4.1 Code Formatting
Run the formatter command defined in the language-specific workflow file.

### 4.2 Run Tests
Run tests for the **affected packages** under the Fast gate. Run tests for every package that depends on the changed interface under the Dependency gate. Run the full test suite under the Final gate. Use the test command defined in the language-specific workflow file.

### 4.3 Run Lint
Run the linter on the **affected packages** under the Fast gate, and on every dependent package under the Dependency gate. Use the lint command defined in the language-specific workflow file.

### 4.4 Run Full Build/Dependency Check
Run this check only under the Dependency gate and the Final gate. Ensure local changes do not break downstream dependencies. Use the check command defined in the language-specific workflow file.

### 4.5 Fix Problems (Circuit Breaker)

Classify every failure before attempting a fix:
- **Implementation failure:** The code or test is wrong.
- **Baseline failure:** The failure was present before the task's first edit, confirmed by the Phase 0 baseline check or by stashing the task's changes and re-running the check.
- **Environment failure:** A missing tool, missing credential, or unavailable service outside the agent's control.
- **Dependency failure:** An upstream package, crate, or module fails independent of this task's code.
- **Flaky-test failure:** A test fails intermittently with no code change between runs.

**CIRCUIT BREAKER:** Count only Implementation failures against the limit. One fix attempt is one verify-fix-verify cycle on a single task. If Implementation failures are not resolved after **2 consecutive fix attempts** on the same task, the agent MUST stop. Mark the task `blocked`, document the failure classification and evidence in Discovered Gotchas & Constraints, and ask the user for guidance to prevent infinite fix loops.

Environment, Dependency, Baseline, and Flaky-test failures never consume an Implementation fix attempt. Document the classification and evidence in Discovered Gotchas & Constraints, and ask the user for the next action if the failure blocks verification.

Do not suppress linter warnings unless there is a justified reason documented in the plan file. See the language-specific workflow file for the exact suppression syntax to avoid.

### 4.6 Task-Scoped Git Staging and Commit

Stage only the files listed in the task's Files to touch, plus any new file the task created:
```bash
git add <files_from_this_tasks_specification>
```
Validate the staged diff before committing:
```bash
git diff --cached --stat
```
Confirm the staged-file list matches the task's Files to touch exactly. Unstage any file the task did not intend to change:
```bash
git restore --staged <unrelated_file>
```
Review the staged diff for credentials, tokens, or private keys:
```bash
git diff --cached
```
If the diff contains a secret, unstage the file, move the secret into an untracked configuration file or an environment variable, and record the incident in Discovered Gotchas & Constraints.
Never stage or commit a plan file. The `project/` directory is local-only and git does not track it.

A task that a later task cannot revert independently is tightly coupled to it. Commit tightly coupled tasks together in one commit, and record the coupling reason in both tasks' Execution Logs. Otherwise, commit each task independently so any single task's commit reverts alone.

Once the selected gate passes for the task, create the commit from the staged files only:
```bash
git commit -m "<task summary>"
```
`<task summary>` is a free-form one-line description of the completed task. This workflow enforces no commit-message convention; follow any convention the repository already uses.

Continue to the next Task in the plan.

---

## Phase 5 — Finalize and Archive Plan

Once all execution tasks are marked as completed `[x]` and all acceptance criteria are met, the plan is considered finished.

Before archiving:
1. Run the Final gate on the entire workspace or project, not only the affected packages.
2. Verify every acceptance criterion explicitly.
3. Record final completion evidence in a new **Final Verification** section at the end of the plan file:
   - **Commands run** and their exit status.
   - **Commit IDs** for every task commit.
   - **Acceptance-criterion results:** one line per criterion in the Acceptance Criteria section.
   - **Residual risks:** known limitations or follow-up work the plan does not cover.
4. Set the plan's Status to `completed`.
5. **Finalize the associated proposal (if any):** When the plan's Feature Summary references a proposal in `docs/proposals/` (see `agentic/ARCHITECT.md`), the proposal is implemented. Update its Status to `implemented`, set its `Implemented` field to the current ISO 8601 date, and move it to `docs/proposals/done/` with a `<yymmdd>_` filename prefix (the implementation date in `YYMMDD` format, so the directory sorts by finalization date):
```bash
git mv docs/proposals/<name>.md docs/proposals/done/<yymmdd>_<name>.md
git commit -m "Mark architecture proposal implemented: <name>"
```
   Also check the documentation before you commit the move. Documents in `docs/` and README files must not link to the proposal. State the facts that readers need in the documents, and cite the implementing commits by hash (see [STYLE.md](STYLE.md), References in Documentation). Find leftover links with:
```bash
grep -rn "proposals/" docs README.md qa --include=*.md | grep -v "^docs/proposals/"
```

If the Final gate or any acceptance criterion fails, do not archive the plan. Classify the failure as in Phase 4.5. For an Implementation failure, append a remediation task to the Execution Tasks section and resume at Phase 3 for that task; the circuit breaker applies to remediation tasks the same as to any other task. For any other failure class, ask the user for the next action.

Rename the plan file: Change the prefix from `PLAN_` to `DONE_` to archive it:
```bash
mv project/PLAN_<name>.md project/DONE_<name>.md
```

---

## Workflow Summary

```text
Feature Request
      │
      ▼
┌─────────────────────────────────────────┐
│ Phase 0: Preflight & Context Recovery   │  ← Resume, pause, or start fresh
└────────────────────┬────────────────────┘
                     ▼
┌─────────────────────────────────────────┐
│ Phase 1: Triage & Handle Ambiguity      │  ← Ask user only for blocking items
└────────────────────┬────────────────────┘
                     ▼
┌─────────────────────────────────────────┐
│ Phase 2: Create PLAN_<name>.md          │  ← Defines Tasks, Scope & Tests
└────────────────────┬────────────────────┘
                     ▼
┌─────────────────────────────────────────┐ ◄──────────┐
│ Phase 3: Execute Task N & Triad Tests   │            │
└────────────────────┬────────────────────┘            │ Loop for
                     ▼                                 │ each Task
┌─────────────────────────────────────────┐            │
│ Phase 4: Verify & Commit Task N         │ ───────────┘
│          (Circuit Breaker: 2 attempts)  │
└────────────────────┬────────────────────┘
                     ▼
┌─────────────────────────────────────────┐
│ Phase 5: Finalize & Archive Plan        │  ← Rename to DONE_<name>.md; move proposal
└─────────────────────────────────────────┘    to docs/proposals/done/
```

---

## Directory Structure

```text
project-root/
├── agentic/
│   ├── WORKFLOW.md                       ← this file
│   ├── STYLE.md                          ← writing style standard
│   └── <language>/                       ← language-specific workflow and review files; the Phase 4 table is the registry
├── project/
│   ├── PLAN_new_feature.md               ← active feature plan
│   └── DONE_some_changes.md              ← completed, archived plan
└── ...
```

> **Note:** The `agentic/` directory most likely has its own nested Git repository. It is therefore **not tracked by the project's Git index**. Do not expect `git status` or `git diff` at the project root to report changes inside `agentic/`. Run Git commands inside `agentic/` itself when working on workflow or style files.
