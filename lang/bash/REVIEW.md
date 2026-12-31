## Overview & Core Principles
This document defines the agentic workflow for multi-pass, role-based code reviews of Bash and POSIX `sh` scripts: host tooling, installers, container entrypoints, init scripts, and scripts that run on embedded targets.

> **Note:** All review documents produced under this workflow follow [STYLE.md](../../STYLE.md).

The review never runs as a single broad pass. It runs in three sequential stages:
1. **Plan Generation** (`REVIEW_PLAN.md`).
2. **Role-Based Incremental Execution** (`INTERMEDIATE_REVIEW.md`).
3. **Final Synthesis** (`FINAL_REVIEW.md`).

### Review Artifact Location
Write all three files to `project/reviews/<review_name>/`.
- Under [WORKFLOW.md](../../WORKFLOW.md) Phase 5, `<review_name>` is the plan name.
- For a standalone review, `<review_name>` is `<branch>_<short_hash>`.
Git does not track `project/`. Never commit review files.

### Multi-Language Diffs
When the diff also touches another language with its own `lang/<lang>/REVIEW.md` (for example, Python), create one combined `REVIEW_PLAN.md`.
Route each file by its own language's trigger table.
When another language invokes or generates a script, add one Quoting & Injection Expert task for that boundary. The task checks argument passing, exit codes, and output format on both sides.

### Determine the Dialect First
Before routing, record the dialect of every changed script in `REVIEW_PLAN.md`: `bash`, `posix-sh`, or `busybox-ash`.
Take the dialect from the shebang, from the interpreter that invokes the script, and from where the script runs (container image, target device, host).
A script without a shebang that runs on a minimal system is `posix-sh` until proven otherwise.
`docs/NOTES.md` may declare the dialect for whole directories.

---

## Baseline Assumptions
- The target code already passes `bash -n` (or `sh -n`), `shellcheck` at the project's severity, and the project's formatter (by default `shfmt`). `docs/NOTES.md` or `docs/TESTING_NOTES.md` may override these tools.
- Do not report formatting, brace style, or lints that `shellcheck` already reports.
- Act as a Principal Engineer. Focus on quoting and injection, portability, and process and cleanup behavior.

---

## STAGE 1: Review Plan Generation (`REVIEW_PLAN.md`)

1. Inspect the provided `git diff` or changed files.
2. Create `REVIEW_PLAN.md` in the review artifact directory, with the dialect table.
3. Split the changes into targeted, domain-specific tasks.
4. **Assign a role** to each task with these heuristics:

| Diff Trigger / Modifiers | Assigned Role | Role Guideline File |
| :--- | :--- | :--- |
| Unquoted expansions, `eval`, `$(...)` built from variables, `xargs`, `find -exec`, `read` without `-r`, `IFS`, globbing, `sed`/`awk` programs built from variables, here-docs with expansion, values from arguments, env, files, or network | `[Role: Quoting & Injection Expert]` | `agentic/lang/bash/review_roles/quoting_injection.md` |
| Scripts in the `posix-sh` or `busybox-ash` dialect, `#!/bin/sh`, `[[`, arrays, `local`, `function`, `echo -e`, `$'...'`, `source`, `pipefail`, GNU-only flags (`sed -i`, `readlink -f`, `grep -P`, `date -d`), external tool additions | `[Role: POSIX Portability Expert]` | `agentic/lang/bash/review_roles/portability.md` |
| `trap`, `set -e`/`-u`/`-o pipefail`, `mktemp`, background jobs `&`, `wait`, `kill`, `exec`, container entrypoints, init and service scripts, PID or lock files, `timeout`, retries, polling loops, idempotent setup | `[Role: Process & Cleanup Expert]` | `agentic/lang/bash/review_roles/process_cleanup.md` |

5. Format every task with an uncompleted checkbox `[ ]`.

### Multi-Role Task Handling
If one diff hunk triggers more than one role, create a separate task for each role on the same code region.
Each role examines the region independently.

### Large Diff Batching
If the diff exceeds 20 files, group related scripts into tasks per directory or functional area.

### Example `REVIEW_PLAN.md` Format:
```markdown
# Review Plan

| Script | Dialect | Source of evidence |
| :--- | :--- | :--- |
| `scripts/install.sh` | bash | shebang `#!/usr/bin/env bash` |
| `overlay/etc/init.d/agent` | busybox-ash | runs on target; `/bin/sh` is BusyBox |

- [ ] **[Role: Quoting & Injection Expert]** Audit argument handling in `scripts/install.sh`
- [ ] **[Role: POSIX Portability Expert]** Check bashisms and BusyBox applet flags in `overlay/etc/init.d/agent`
- [ ] **[Role: Process & Cleanup Expert]** Check trap, temp files, and re-run safety in `scripts/install.sh`
```

---

## STAGE 2: Incremental Role Execution (`INTERMEDIATE_REVIEW.md`)

Execute tasks from `REVIEW_PLAN.md` one by one. Do not analyze multiple tasks at the same time.

> **Parallel mode (optional):** With the user's approval, run this stage with one sub-agent per role as defined in [REVIEW_AGENTS.md](../../REVIEW_AGENTS.md). Stages 1 and 3 stay the same.

For each task:

**Step 2.1: Load Just-In-Time (JIT) Role Context**
Before inspecting code, read the assigned role's guideline file:
- [Role: Quoting & Injection Expert] → `agentic/lang/bash/review_roles/quoting_injection.md`
- [Role: POSIX Portability Expert] → `agentic/lang/bash/review_roles/portability.md`
- [Role: Process & Cleanup Expert] → `agentic/lang/bash/review_roles/process_cleanup.md`

Adopt the mindset, checklist, anti-patterns, and best practices in that file.
Also read `docs/NOTES.md` (if present) and `agentic/lang/bash/notes/` for project and toolchain constraints.

**Step 2.2: Inspect Code & Append Findings**
Inspect the code only through the loaded role.
Append findings to `INTERMEDIATE_REVIEW.md` with this template:
```markdown
### [Role Name] Task Title

#### 🚨 Issues Found
- **[Severity: CRITICAL | WARNING | NITPICK]** `path/to/script.sh:line_number`
  - **Summary:** Concise description of the problem.
  - **Risk:** Technical consequence (for example, word splitting on paths, bashism under ash, temp file leak, re-run failure).
  - **Suggested Fix:** Concrete shell code for the script's dialect.

#### ✨ Good Practices
- Highlight robust quoting, portable constructs, or clean trap handling.
```

**Step 2.3: Update Plan**
Mark the completed task `[x]` in `REVIEW_PLAN.md`.

**Step 2.4: Optional Verification**
Confirm or refute a finding with a cheap and safe check:
- Portability findings: `dash -n <script>`, `busybox sh -n <script>`, or `shellcheck --shell=sh <script>`; run the script under `busybox sh` in a container when available.
- Quoting findings: run the function with a hostile argument (spaces, `*`, newline, leading `-`) and stubbed external commands on `PATH`.
- Cleanup findings: send `SIGINT` or `SIGTERM` mid-run, then list leftover temp files and processes; run the script twice in a row.
Record verification results in the task's `INTERMEDIATE_REVIEW.md` entry.
Never run an installer, init script, or verification step against the user's real system or a real device without explicit user approval.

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
- A bashism in a script whose dialect is `posix-sh` or `busybox-ash` and that runs on its target is `CRITICAL`, because the script fails there.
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
    └── bash/
        ├── review_roles/
        │   ├── quoting_injection.md
        │   ├── portability.md
        │   └── process_cleanup.md
        └── REVIEW.md
```

To add a role, create a file in `review_roles/` with the same sections (Persona & Mindset, Inspection Checklist, Anti-Patterns, Best Practices, Severity Criteria), then add a row to the Stage 1 table and a line to Step 2.1.
