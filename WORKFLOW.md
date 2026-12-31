# WORKFLOW.md

This document defines the strict workflow for implementing features, bug fixes, and refactors in this project.
Every change must follow these phases in order to ensure quality, avoid infinite loops, and maintain a clean history.

## Plan File Location

Plan files live in the `project/` directory at the repository root.
Git must not track plan files. Plan files exist only on the local machine.
Users exclude `project/` through a global ignore file, such as `~/.config/git/ignore`.
Fresh-context sessions rely on these local files for context recovery.

## Language Notes

The `agentic/lang/<lang>/notes/` directory stores durable, language-specific learnings captured during development: conventions, toolchain gotchas, and reusable patterns that outlive any single plan.
Create the `notes/` directory inside the relevant language folder when writing the first note. Give each note a short `snake_case` filename.
Consult these notes during Phase 1 triage and Phase 2 plan drafting.
When Phase 3–4 work exposes a reusable, language-level fact (not a project-specific detail), record it in `agentic/lang/<lang>/notes/` in addition to the plan's Discovered Gotchas & Constraints.

## Change Tiers

Classify each request before Phase 0.

- **Trivial change:** Matches every Trivial Criterion below. Needs no proposal and no plan file. Follows the Trivial Path instead of Phases 0–6, and requires explicit user confirmation before the first edit.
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

### Trivial Criteria

A change is Trivial only when it meets all of these criteria:
- It matches no High-Risk Category.
- It changes no public interface, CLI option, exit code, config schema, file format, or dependency.
- It is one of these kinds:
  - **Non-executable change:** Documentation, comments, typos, log or message wording, formatting, or configuration that does not change runtime behavior.
  - **Small fix:** A local correction of existing behavior in one source file, at most 10 changed lines in that file, plus the tests that cover it.
- No proposal, sketch slice, or acceptance criterion depends on it.

When in doubt, classify the change as Minor. The user may also reclassify any change.

---

## Trivial Path

Use this path instead of Phases 0–6 for a Trivial change.

1. **Preflight:** Confirm the directory is a Git repository. Run `git status --porcelain` and note every pre-existing change. Never stage a pre-existing change.
2. **Discuss and confirm:** Present the change to the user before any edit:
   - The files and the approximate lines to change.
   - The Trivial Criterion the change meets.
   - For a Small fix: the root cause, the fix, and the regression test.
   - For a Non-executable change: how you verify it (for example, a render check, a parse check, or a link check).
   - The commit message.
   Wait for explicit confirmation. Do not edit files before the user confirms.
3. **Test first (Small fix only):** Write a regression test that fails before the fix. Add an edge or negative case when the fix touches a boundary value, an error path, or input validation.
4. **Apply the change:** Change only the confirmed files.
5. **Verify:** Run the Fast gate for the affected package (Phase 4, with commands from `docs/NOTES.md`, `docs/TESTING_NOTES.md`, or the language-specific workflow file). Confirm the regression test now passes. For a Non-executable change, run the verification you named in step 2.
6. **Self-review:** Check the diff against items 1, 2, and 5 of the Baseline Change Review Checklist in Phase 5.2.
7. **Commit:** Stage only the files confirmed in step 2 plus their tests, and commit under Phase 4.6 rules. One Trivial change produces one commit.
8. **Report:** Tell the user the commit hash, the verification commands, and their results.

**Active plan on the same branch:** A Trivial change may land while a plan is `active`. Record its commit hash in that plan's Discovered Gotchas & Constraints as an out-of-plan commit. Phase 5 excludes that commit from the plan's review scope.

**Escalation:** Stop and ask the user when the change stops meeting the Trivial Criteria. For example, the fix needs a second source file, exceeds 10 lines, changes an interface, or the test exposes a deeper defect. With the user's approval, continue as a Minor or Standard change from Phase 0.

**Circuit breaker:** The Phase 4.5 limit applies. After 2 failed fix attempts, stop and ask the user.

---

## Plan Lifecycle

Each plan has exactly one state:

- **active:** The agent or the user is currently working the plan.
- **blocked:** The circuit breaker stopped the plan. It resumes only after the user provides guidance.
- **paused:** The user set the plan aside to work on a different plan or branch. It resumes when the user selects it again.
- **completed:** All execution tasks are `[x]`, Phase 5 change review passes, and all acceptance criteria pass. Phase 6 archives it.
- **stale:** The plan's Last Update is more than 14 days old. Phase 0 asks the user to resume, pause, or discard it.

Each plan records this metadata directly below the Workflow Reference blockquote:
- **Branch:** The Git branch the plan targets.
- **Base Commit:** Short Git commit hash recorded at Phase 0 before the first edit (used as the diff base for Phase 5 Change Review).
- **Owner:** The user or agent session driving the plan.
- **Status:** One of the five plan states above.
- **Tier:** `standard` or `minor` (see Change Tiers). A High-Risk Category plan always uses `standard`.
- **Risk Tier:** `normal`, or `high:<category>` naming the matched High-Risk Category.
- **Verification Tier:** The minimum gate any task in the plan may use: `dependency` when the plan contains a High-Risk Category task, otherwise `fast`. Section 4.0 raises the gate for individual tasks as required; it never lowers a task below this minimum. See Verification Gates.
- **Last Update:** ISO 8601 timestamp of the most recent Execution Log change.

Only one plan may hold Status `active` per branch. A plan on another branch never blocks work on the current branch. Because `project/` is local and untracked, each Git worktree keeps its own `project/` directory unless symlinked, so plans in another worktree do not block the current branch either.

When the circuit breaker sets a task to `blocked`, set the plan's Status to `blocked` as well. When the user provides guidance and the task resumes, return the plan's Status to `active`.

If the user switches branches while a plan is `active`, set that plan's Status to `paused`. If a plan's recorded Branch no longer exists because it was deleted or merged, ask the user to discard the plan or re-target it to a new branch.

---

## Verification Gates

Phase 4 selects one of three gates for each task:

- **Fast gate:** Formatter, tests for the affected package, and lint for the affected package.
- **Dependency gate:** Fast gate checks, plus checks for shared API, manifest, dependency, or cross-package impact.
- **Final gate:** Complete workspace or project checks, plus explicit verification of every acceptance criterion.

Phase 4 and the language-specific workflow files define which change types select each gate.
Phase 6 always runs the Final gate before archiving a plan.

If `docs/TESTING_NOTES.md` exists at the repository root, consult it during Phase 2 test planning and before any Final gate that includes e2e coverage. It documents how to run the project's existing end-to-end testing infrastructure; prefer those documented commands and suites over ad-hoc harnesses, and record e2e results in the plan's Final Verification section.

### Gates and Test Tiers

Projects often split tests into tiers by speed or required environment (for example, unit, integration, hardware-in-the-loop).
When `docs/TESTING_NOTES.md` defines tiers, record in `docs/NOTES.md` which tiers each gate runs and which change types add a tier.
Without such a record, apply these defaults:
- **Fast gate:** Tiers that need no network, no privileges, no containers or VMs, and no hardware.
- **Dependency gate:** The Fast gate tiers, plus every tier that exercises the changed integration point.
- **Final gate:** Every tier the current environment can run.

Ask the user before running a tier that needs real hardware, privileged access, or an external service.
When a gate skips a tier, record the tier and the reason in the Execution Log's Verification field (or in Final Verification for the Final gate).

---

## Writing Style Standard

> **Note:** All plans and documentation under this workflow follow [STYLE.md](STYLE.md).

---

## Phase 0 — Preflight and Context Recovery

A Trivial change skips Phases 0–6 and follows the Trivial Path (see Change Tiers).

Before starting any other new work, run these checks in order:

1. **Repository check:** Confirm the current directory is inside a Git repository. Stop and ask the user if it is not.
2. **Branch and base commit check:** Note the current branch name and `git rev-parse --short HEAD`. A resumed plan keeps its recorded values. A new plan copies these values into its Branch and Base Commit fields when Phase 2 creates the plan file. Make no edit before Phase 2 records the Base Commit.
3. **Worktree check:** Run `git status --porcelain`. If it reports changes, note each changed file as a pre-existing change before making any edit. Record the list in the plan's Discovered Gotchas & Constraints section (a new plan records it when Phase 2 creates the plan file). Never attribute a pre-existing change to a new task, and never stage a pre-existing change as part of a task commit.
4. **Plan check:** List the `project/` directory for `PLAN_*.md` files, then apply the first matching rule:
   - A plan with Status `active` and a Branch matching the current branch: resume it from its last incomplete task.
   - A plan with a Branch that does not match the current branch: leave it untouched. It never blocks work on the current branch.
   - A plan with Status `blocked`: ask the user for guidance before resuming it.
   - A plan with Status `paused`: ask the user whether to resume it or start a new plan.
   - A plan with a Last Update more than 14 days old: set its Status to `stale` and ask the user to resume, pause, or discard it.
   - No matching plan exists: proceed to Phase 1 to start a new plan.
5. **Document check:** Run `python3 agentic/scripts/agentic-lint.py check --only plans`. Fix plan metadata errors before resuming a plan. Treat a second `active` plan on the branch as a blocking issue for the user.
6. **Baseline check:** When the new or resumed work touches executable code, run the Fast gate test set once before the first edit. `docs/TESTING_NOTES.md` or `docs/NOTES.md` define that set when present; otherwise use the language-specific workflow file. Record any failure present before the first edit in the plan's Discovered Gotchas & Constraints as a Baseline failure. A Baseline failure never counts against the circuit-breaker limit in Phase 4.5.

Do not create a new plan on a branch that already has a plan with Status `active`.

---

## Phase 1 — Triage and Handle Ambiguity

Before writing any code, the agent must:

- **Check proposal validation freshness (when implementing a proposal).** Run `python3 agentic/scripts/agentic-lint.py check --only validation`. It compares the proposal's Validation Record (see [VALIDATE.md](VALIDATE.md) 5.3) with the current proposal text and with commits that changed the files the proposal references. If the proposal has no validation record, or if newer commits changed the proposal or affected files since validation, warn the user that validation may be stale and ask whether to re-run [VALIDATE.md](VALIDATE.md) before creating `project/PLAN_<name>.md`.
- **Classify risk.** Check the request against the High-Risk Categories in Change Tiers. Record the matched category, or `normal` if none matches.
- **Identify blocking ambiguities.** A blocking ambiguity is a requirement gap that changes the feature's scope, acceptance criteria, or public interface depending on its answer.
- **Identify safe assumptions.** A safe assumption is a reasonable default that changes neither scope, acceptance criteria, nor public interface. Record it in the plan instead of asking the user.
- **Identify discoverable questions.** A discoverable question has an answer available in the codebase, existing documentation, or version control history. Answer it through exploration instead of asking the user.
- **Consult project and language notes.** Read `docs/NOTES.md` (if present) for project-specific engineering constraints, and review `agentic/lang/<lang>/notes/` (if present) for durable language conventions, toolchain gotchas, and patterns relevant to the request.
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
- **Template:** Copy [templates/plan.md](templates/plan.md). It holds the Workflow Reference blockquote, the Plan Lifecycle metadata, every section, and the task format. Write standard relative Markdown links resolved from `project/` (for example, `../agentic/WORKFLOW.md`).
- A **Standard change** plan keeps all 8 sections of the template.
- A **Minor change** plan keeps only Feature Summary and Execution Tasks. It states the Triad Test Plan inside each task's Specification instead of a separate Testing Strategy section, and it never omits the Triad Test Plan itself.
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

Write the tests from the Triad Test Plan before writing the implementation code for bug fixes and stable contracts. For exploratory API design, refactors, or FFI/hardware boundaries where test-first causes signature churn, write the Triad tests alongside the implementation within the same task before running Phase 4 verification. The Testing Triad Mandate still applies in full to every executable task.

To ensure resilience against context window resets ("fresh context problem"), every task MUST be split into a Specification (defined during Phase 2) and an Execution Log (filled during Phases 3–4).

Each item in the Execution Tasks section uses the task format in [templates/plan.md](templates/plan.md).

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
| Rust | [lang/rust/RUST_WORKFLOW.md](lang/rust/RUST_WORKFLOW.md) |
| Go | [lang/go/GO_WORKFLOW.md](lang/go/GO_WORKFLOW.md) |
| Python | [lang/python/PYTHON_WORKFLOW.md](lang/python/PYTHON_WORKFLOW.md) |
| F# | [lang/fs/FS_WORKFLOW.md](lang/fs/FS_WORKFLOW.md) |
| Bash | [lang/bash/BASH_WORKFLOW.md](lang/bash/BASH_WORKFLOW.md) |

If the project's language has no dedicated workflow file, ask the user for the exact format, test, lint, and dependency-check commands before proceeding with Phase 4.

The language-specific commands are defaults. When `docs/NOTES.md` or `docs/TESTING_NOTES.md` defines a command for a gate, that command takes precedence.

### Multi-Language Tasks

A task may change files in more than one language (for example, a Python controller and the shell script it invokes).
- Select one gate for the whole task: the highest gate that any affected language's 4.0 mapping requires.
- A change on a boundary between languages (one language invokes, generates, or parses the output of the other) counts as a shared interface. It selects at least the Dependency gate.
- Run steps 4.1–4.4 with each affected language's commands, each on that language's files.
- The Final gate runs the final project check of every language the project contains.
Record each language's commands and results in the Execution Log's Verification field.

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

**CIRCUIT BREAKER:** Count only Implementation failures against the limit. One fix attempt is one verify-fix-verify cycle addressing the same root cause or failing check on a single task. If the same Implementation failure is not resolved after **2 consecutive fix attempts** (or the agent makes no forward progress across 2 consecutive cycles), the agent MUST stop. Mark the task `blocked`, document the failure classification and evidence in Discovered Gotchas & Constraints, and ask the user for guidance to prevent infinite fix loops. Fixing one failure and hitting a distinct follow-up check (for example, a new linter warning in freshly added lines) starts a fresh count for that distinct cause.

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

## Phase 5 — Review Changes and Shortened Fix-Validation Cycle

After all execution tasks are marked `[x]` (or explicitly `skipped` by the user), review the full plan diff before finalizing.
This phase catches integration bugs, missed edge cases, scope drift, and architectural regressions that per-task verification does not catch.

### 5.1 Prepare the Review Scope

Inspect the complete diff and commit history produced by this plan against the `Base Commit` recorded in Phase 0:
```bash
git log --oneline <base_commit>..HEAD
git diff --stat <base_commit>..HEAD
git diff <base_commit>..HEAD
```
Exclude every out-of-plan Trivial commit listed in Discovered Gotchas & Constraints from the review scope. Review those commits only where they overlap a file the plan changed.
If the branch was rebased or merged from an upstream branch after Phase 0, resolve the effective base with `git merge-base <upstream_branch> HEAD` (or update `Base Commit` to the new base commit and record the reason and date in Discovered Gotchas & Constraints) so Phase 5 reviews only this plan's commits.

### 5.2 Conduct Change Review

Select the review depth based on the Change Tier and available language review guides:
- **Standard change plans and all High-Risk Category plans:**
  - If `agentic/lang/<lang>/REVIEW.md` exists for the modified language, execute [REVIEW.md](REVIEW.md) paired with that language supplement against `<base_commit>..HEAD`.
  - If the diff spans several languages, create one combined review plan per [REVIEW.md](REVIEW.md). Route each file by its own language's supplement, and review files in a language without a supplement with the Baseline Change Review Checklist.
  - For a large diff, propose the parallel role-agent mode in [REVIEW_AGENTS.md](REVIEW_AGENTS.md). Use it only with the user's approval.
  - Otherwise, review `<base_commit>..HEAD` using the Baseline Change Review Checklist below.
- **Minor change plans** (`normal` risk, single file, at most 50 lines):
  - Review `<base_commit>..HEAD` directly using the Baseline Change Review Checklist below.

#### Baseline Change Review Checklist
1. **Scope and contract compliance:** Confirm every changed file matches the plan's Scope, linked Proposal (if any), and Acceptance Criteria with no unintended edits.
2. **Correctness and edge cases:** Check boundary inputs, error paths, state transitions, and resource cleanup across modified code.
3. **Concurrency, security, and trust boundaries:** Check locking, shared state, input validation, error leaks, and secret handling.
4. **API and boundary impact:** Verify public signatures, config schemas, and module boundaries stay consistent with callers.
5. **Test adequacy:** Confirm Triad tests verify real behavior and failure modes without weakening or deleting existing tests.

Classify every finding:
- **`CRITICAL`:** Correctness bug, safety or security hazard, broken contract, or unmet acceptance criterion. Blocks Phase 6 archival.
- **`WARNING`:** Non-trivial risk, missing edge-case coverage, or maintainability flaw. Fix unless the user explicitly accepts it as a residual risk.
- **`NITPICK`:** Optional minor improvement. Does not block Phase 6.

Record the review verdict (`APPROVE`, `NEEDS_CHANGES`, or `BLOCK`) and findings list in a **Change Review** section at the end of the plan file.
If the verdict is `APPROVE` (zero `CRITICAL` findings and no unresolved actionable `WARNING` findings), proceed directly to Phase 6.

### 5.3 Shortened Fix-Validation Cycle

When Phase 5 reports `CRITICAL` findings, actionable `WARNING` findings, or user-requested post-review fixes, run this shortened cycle instead of creating a new plan or repeating Phases 0–2:

1. **Scope check:** Confirm each fix stays inside the plan's existing Scope and Acceptance Criteria. If a finding exposes an architectural flaw or requires changing Scope or Acceptance Criteria, stop and ask the user (amend the plan with user approval or open a new proposal under [PROPOSAL.md](PROPOSAL.md)).
2. **Record pre-fix commit:** Record `git rev-parse --short HEAD` as `<pre_fix_commit>`.
3. **Apply fix and regression tests:** Fix the reported findings. Add or tighten automated tests covering each `CRITICAL` or `WARNING` finding whenever executable code changes.
4. **Targeted verification (shortened gate):**
   - Run the **Fast gate** (formatter, linter, affected-package tests) for fixes confined to one package with no High-Risk Category impact.
   - Run the **Dependency gate** for fixes touching a shared API, manifest, dependency, cross-package file, or High-Risk Category.
   - Skip unrelated workspace-wide or slow end-to-end suites during intermediate fix iterations unless the fix touches code those suites exercise.
   - Classify any failure using Phase 4.5 rules; the Phase 4.5 Implementation failure circuit breaker still applies.
5. **Scoped re-review (shortened fix validation):**
   - Inspect only the fix diff (`git diff <pre_fix_commit>..HEAD`) plus direct callers and boundaries touched by the fix.
   - Confirm each targeted finding is resolved and introduced no new regression.
   - Do not re-run a full multi-pass review over untouched code.
6. **Commit and log:** Stage only files modified by the fix under Phase 4.6 rules, commit atomically (`Fix review findings: <short summary>`), and append the iteration record (findings resolved, gate executed, scoped re-review outcome, commit hash) to the plan's **Change Review** section.

**REVIEW-FIX CIRCUIT BREAKER:** Allow at most **2 consecutive review-fix iterations** in Phase 5. If `CRITICAL` findings remain after 2 iterations, set the plan's Status to `blocked`, document the unresolved findings and evidence in Discovered Gotchas & Constraints, and ask the user for guidance.

Once no `CRITICAL` findings remain and every `WARNING` is either resolved or explicitly accepted by the user as residual risk, update the review verdict to `APPROVE` and proceed to Phase 6.

---

## Phase 6 — Finalize and Archive Plan

Once all execution tasks are `[x]`, Phase 5 Change Review reaches `APPROVE`, and all acceptance criteria are met, the plan is ready to archive.

Before archiving:
1. Run the Final gate on the entire workspace or project at the final `HEAD` (always re-run after any Phase 5 fix commit).
2. Verify every acceptance criterion explicitly.
3. Record final completion evidence in a new **Final Verification** section at the end of the plan file:
   - **Commands run** and their exit status.
   - **Change Review verdict** and summary of any Phase 5 fix iterations.
   - **Commit IDs** for every task commit and Phase 5 fix commit.
   - **Acceptance-criterion results:** one line per criterion in the Acceptance Criteria section.
   - **Residual risks:** known limitations, user-accepted `WARNING` items, or follow-up work the plan does not cover.
4. Set the plan's Status to `completed`.
5. **Finalize the associated proposal (if any):** When the plan's Feature Summary references a proposal in `docs/proposals/` (see `agentic/PROPOSAL.md`), the proposal is implemented. Update its Status to `implemented`, set its `Implemented` field to the current ISO 8601 date, adjust any file-relative Markdown links inside the proposal for the extra directory depth (`../../` → `../../../`), and move it to `docs/proposals/done/` with a `<yymmdd>_` filename prefix (the implementation date in `YYMMDD` format, so the directory sorts by finalization date):
```bash
git mv docs/proposals/<name>.md docs/proposals/done/<yymmdd>_<name>.md
git commit -m "Mark architecture proposal implemented: <name>"
```
   If `docs/NOTES.md` excludes `docs/proposals/done/` from Git (see Archive Policy in [PROPOSAL.md](PROPOSAL.md)), move the file with `mv` instead and remove it from the index with `git rm --cached docs/proposals/<name>.md` before you commit.
   Before you commit the move, remove documentation links to the proposal (see [STYLE.md](STYLE.md), References in Documentation). Find them with:
```bash
python3 agentic/scripts/agentic-lint.py check --only doc-links,proposals
```
6. **Sync source sketch roadmap (if applicable):** If the plan implemented a slice from `docs/SKETCH.md` or `docs/sketches/<name>.md`, mark that roadmap entry `implemented` with the short implementing commit hashes per [SKETCH.md](SKETCH.md) Phase 4.2 (never link to `docs/proposals/`).

If the Final gate or any acceptance criterion fails, do not archive the plan. Classify the failure as in Phase 4.5. For an Implementation failure, resolve it through the Phase 5.3 shortened fix-validation cycle when the fix stays localized, or append a remediation task to Execution Tasks and resume at Phase 3 when broader work is required; the circuit breaker applies in both cases. For any other failure class, ask the user for the next action.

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
│ Phase 0: Preflight & Context Recovery   │  ← Record Base Commit; resume, pause, or start fresh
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
┌─────────────────────────────────────────┐ ◄──────────┐
│ Phase 5: Review Changes (Full Plan Diff)│            │ Shortened fix-validation
│          & Fix-Validation Loop          │ ───────────┘ loop (max 2 iterations)
└────────────────────┬────────────────────┘
                     ▼
┌─────────────────────────────────────────┐
│ Phase 6: Finalize & Archive Plan        │  ← Final gate on HEAD; DONE_<name>.md;
└─────────────────────────────────────────┘    move proposal to docs/proposals/done/
```

---

> **Note:** `agentic/` usually is a separate nested Git repository that the project does not track. Run Git commands inside `agentic/` when you change workflow files. See [README.md](README.md) for the directory layout.
