## Overview & Core Principles
This document defines the agentic workflow for multi-pass, role-based code reviews in Python codebases: automation, orchestration, CLI tools, test harnesses, and services.

> **Note:** All review documents produced under this workflow follow [STYLE.md](../../STYLE.md).

The review never runs as a single broad pass. It runs in three sequential stages:
1. **Plan Generation** (`REVIEW_PLAN.md`).
2. **Role-Based Incremental Execution** (`INTERMEDIATE_REVIEW.md`).
3. **Final Synthesis** (`FINAL_REVIEW.md`).

### Review Artifact Location
Write all three files to `project/reviews/<review_name>/`.
- Under [WORKFLOW.md](../../WORKFLOW.md) Phase 5, `<review_name>` is the plan name (for example, `project/reviews/analytics_integration/`).
- For a standalone review, `<review_name>` is `<branch>_<short_hash>`.
Git does not track `project/`. Never commit review files.

### Multi-Language Diffs
When the diff also touches another language with its own `lang/<lang>/REVIEW.md` (for example, Bash), create one combined `REVIEW_PLAN.md`.
Route each file by its own language's trigger table.
When Python invokes, generates, or parses the output of a script in the other language, add one Process & Shell Safety Expert task for that boundary. The task checks argument passing, exit-code handling, and output parsing on both sides.

---

## Baseline Assumptions
- The target code already passes the project's formatter, linter, and type checker (by default `ruff format`, `ruff check`, `mypy`; `docs/NOTES.md` or `docs/TESTING_NOTES.md` may override them).
- Do not report syntax issues, formatting, import order, or micro-style lints.
- Act as a Principal Engineer. Focus on process and shell safety, resource lifecycle, reliability of external I/O, and architecture.

---

## STAGE 1: Review Plan Generation (`REVIEW_PLAN.md`)

1. Inspect the provided `git diff` or changed files.
2. Create `REVIEW_PLAN.md` in the review artifact directory.
3. Split the changes into targeted, domain-specific tasks.
4. **Assign a role** to each task with these heuristics:

| Diff Trigger / Modifiers | Assigned Role | Role Guideline File |
| :--- | :--- | :--- |
| `subprocess`, `os.system`, `os.exec*`, `shlex`, `shell=True`, command lists built from variables, `env=`, generated shell or config text, `eval`/`exec`, `pickle`/`yaml.load` on external data | `[Role: Process & Shell Safety Expert]` | `agentic/lang/python/review_roles/process_shell.md` |
| `Popen`, `with`/`contextlib`, `ExitStack`, `atexit`, `signal`, `tempfile`, sockets, file handles, containers, VMs, network interfaces, mounts, background workers, `try`/`finally` | `[Role: Resource Lifecycle Expert]` | `agentic/lang/python/review_roles/resource_lifecycle.md` |
| `timeout=`, `time.sleep`, polling loops, retries, serial/socket/HTTP I/O, `threading`, `asyncio`, `concurrent.futures`, queues, wall-clock vs monotonic time, state machines over external devices | `[Role: Reliability & External I/O Expert]` | `agentic/lang/python/review_roles/reliability.md` |
| New modules or packages, public functions and classes, `Protocol`/ABC, `dataclass`, exception hierarchies, CLI arguments and exit codes, config schemas, import-time side effects, dependency additions | `[Role: Principal Python Architect]` | `agentic/lang/python/review_roles/architecture.md` |

5. Format every task with an uncompleted checkbox `[ ]`.

### Multi-Role Task Handling
If one diff hunk triggers more than one role, create a separate task for each role on the same code region.
For example, a `Popen` call with a `timeout` and a command built from config triggers all three of Process & Shell Safety, Resource Lifecycle, and Reliability.
Each role examines the region independently.

### Large Diff Batching
If the diff exceeds 20 files, group related files into tasks per module or functional area instead of one task per file.

### Example `REVIEW_PLAN.md` Format:
```markdown
# Review Plan

- [ ] **[Role: Process & Shell Safety Expert]** Audit command construction in `tool/runner.py`
- [ ] **[Role: Resource Lifecycle Expert]** Check child process and temp directory cleanup in `tool/runner.py`
- [ ] **[Role: Reliability & External I/O Expert]** Check serial read timeouts and retry policy in `tool/console.py`
- [ ] **[Role: Principal Python Architect]** Evaluate the new driver interface in `tool/drivers/base.py`
```

---

## STAGE 2: Incremental Role Execution (`INTERMEDIATE_REVIEW.md`)

Execute tasks from `REVIEW_PLAN.md` one by one. Do not analyze multiple tasks at the same time.

> **Parallel mode (optional):** With the user's approval, run this stage with one sub-agent per role as defined in [REVIEW_AGENTS.md](../../REVIEW_AGENTS.md). Stages 1 and 3 stay the same.

For each task:

**Step 2.1: Load Just-In-Time (JIT) Role Context**
Before inspecting code, read the assigned role's guideline file:
- [Role: Process & Shell Safety Expert] → `agentic/lang/python/review_roles/process_shell.md`
- [Role: Resource Lifecycle Expert] → `agentic/lang/python/review_roles/resource_lifecycle.md`
- [Role: Reliability & External I/O Expert] → `agentic/lang/python/review_roles/reliability.md`
- [Role: Principal Python Architect] → `agentic/lang/python/review_roles/architecture.md`

Adopt the mindset, checklist, anti-patterns, and best practices in that file.
Also read `docs/NOTES.md` (if present) for project-specific constraints that the role must enforce.

**Step 2.2: Inspect Code & Append Findings**
Inspect the code only through the loaded role.
Append findings to `INTERMEDIATE_REVIEW.md` with this template:
```markdown
### [Role Name] Task Title

#### 🚨 Issues Found
- **[Severity: CRITICAL | WARNING | NITPICK]** `path/to/file.py:line_number`
  - **Summary:** Concise description of the problem.
  - **Risk:** Technical consequence (for example, command injection, leaked process, hang without timeout, broken CLI contract).
  - **Suggested Fix:** Concrete idiomatic Python code or refactoring pattern.

#### ✨ Good Practices
- Highlight robust cleanup, explicit contracts, or well-tested failure paths.
```

**Step 2.3: Update Plan**
Mark the completed task `[x]` in `REVIEW_PLAN.md`.

**Step 2.4: Optional Verification**
Confirm or refute a finding with a targeted check when the check is cheap and safe:
- Injection or quoting findings: call the function with a hostile argument (spaces, `;`, `$()`, leading `-`) in a unit test with a stubbed executable.
- Lifecycle findings: run the test with `-W error::ResourceWarning`, or interrupt it with `SIGINT` and list leftover processes and temp files.
- Reliability findings: run the test with the external endpoint stubbed to hang or to fail, and confirm the timeout and error path.
- Concurrency findings: run the affected tests repeatedly (`pytest --count` with `pytest-repeat`, or a shell loop).
Record verification results in the task's `INTERMEDIATE_REVIEW.md` entry.
Never run a verification step against real hardware, production services, or the user's real environment without explicit user approval.

---

## STAGE 3: Final Synthesis (`FINAL_REVIEW.md`)

Once every task in `REVIEW_PLAN.md` is `[x]`:
1. Read the entire `INTERMEDIATE_REVIEW.md`.
2. Deduplicate overlapping findings from different roles.
3. Apply the **Severity Escalation Rules**.
4. Write `FINAL_REVIEW.md` in the format below.

### Severity Escalation Rules
- If two or more roles independently flag `WARNING` findings on the same code region, escalate to `CRITICAL`.
- If a `WARNING` from one role enables or worsens a `CRITICAL` finding from another role, escalate the `WARNING` to `CRITICAL`.
- Document the escalation reason in the final report.

### Review Metadata Header
`INTERMEDIATE_REVIEW.md` and `FINAL_REVIEW.md` must begin with this header:
```markdown
<!-- Review Metadata -->
<!-- Date: YYYY-MM-DDTHH:MM:SSZ -->
<!-- Commit: <git_commit_hash> -->
<!-- Branch: <git_branch> -->
<!-- Range: <base_commit>..<head_commit> -->
<!-- Files Changed: <count> -->
<!-- Roles Invoked: <comma-separated list> -->
```

```markdown
# Final Code Review Report

<!-- Review Metadata (as above) -->

## Executive Summary
- **Overall Verdict:** `APPROVE` | `NEEDS_CHANGES` | `BLOCK`
- Summary of code quality and key risks in 2–3 sentences.

## 🚨 Blockers & Critical Issues (Must Fix)

## ⚠️ Important Recommendations

## ✨ Highlights & Good Practices

## 🔍 Nitpicks & Minor Notes (Optional)
```
5. Summarize the verdict in the agent chat and point the user to `FINAL_REVIEW.md`.
6. Keep `REVIEW_PLAN.md` and `INTERMEDIATE_REVIEW.md` as an audit trail.

Under [WORKFLOW.md](../../WORKFLOW.md) Phase 5, also copy the verdict and the findings list into the plan's Change Review section.

---

### Folder Structure

```text
agentic/
└── lang/
    └── python/
        ├── review_roles/
        │   ├── process_shell.md
        │   ├── resource_lifecycle.md
        │   ├── reliability.md
        │   └── architecture.md
        └── REVIEW.md
```

To add a role, create a file in `review_roles/` with the same sections (Persona & Mindset, Inspection Checklist, Anti-Patterns, Best Practices, Severity Criteria), then add a row to the Stage 1 table and a line to Step 2.1.
