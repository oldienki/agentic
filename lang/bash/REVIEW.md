# Bash / POSIX `sh` Code Review Supplement

> **Note:** Read [REVIEW.md](../../REVIEW.md) first for the 3-stage workflow, report templates, metadata headers, severity escalation rules, parallel mode ([REVIEW_AGENTS.md](../../REVIEW_AGENTS.md)), and Phase 5 integration.

## Baseline Assumptions

- The target code already passes `bash -n` (or `sh -n`), `shellcheck` at the project's severity, and the project's formatter (by default `shfmt`; `docs/NOTES.md` or `docs/TESTING_NOTES.md` may override them).
- Focus on quoting and injection, portability, and process and cleanup behavior.

## Pre-Routing Step: Determine the Dialect First

Before assigning tasks in Stage 1, record the dialect of every changed script in `REVIEW_PLAN.md`: `bash`, `posix-sh`, or `busybox-ash`.
Determine dialect from the shebang, invoking interpreter, runtime environment (container image, target device, host), and `docs/NOTES.md` directory rules.
Treat a script without a shebang running on a minimal system as `posix-sh` until proven otherwise.

## Multi-Language Boundary Note

When another language invokes or generates a shell script, add one `[Role: Quoting & Injection Expert]` task for that boundary checking argument passing, exit codes, and output format on both sides.

## Stage 1: Role Trigger Table

| Diff Trigger / Modifiers | Assigned Role | Role Guideline File |
| :--- | :--- | :--- |
| Unquoted expansions, `eval`, `$(...)` built from variables, `xargs`, `find -exec`, `read` without `-r`, `IFS`, globbing, `sed`/`awk` programs built from variables, here-docs with expansion, values from arguments, env, files, or network | `[Role: Quoting & Injection Expert]` | `agentic/lang/bash/review_roles/quoting_injection.md` |
| Scripts in the `posix-sh` or `busybox-ash` dialect, `#!/bin/sh`, `[[`, arrays, `local`, `function`, `echo -e`, `$'...'`, `source`, `pipefail`, GNU-only flags (`sed -i`, `readlink -f`, `grep -P`, `date -d`), external tool additions | `[Role: POSIX Portability Expert]` | `agentic/lang/bash/review_roles/portability.md` |
| `trap`, `set -e`/`-u`/`-o pipefail`, `mktemp`, background jobs `&`, `wait`, `kill`, `exec`, container entrypoints, init and service scripts, PID or lock files, `timeout`, retries, polling loops, idempotent setup | `[Role: Process & Cleanup Expert]` | `agentic/lang/bash/review_roles/process_cleanup.md` |

### Example `REVIEW_PLAN.md`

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

## Stage 2: Role File Map (Step 2.1)

- `[Role: Quoting & Injection Expert]` → `agentic/lang/bash/review_roles/quoting_injection.md`
- `[Role: POSIX Portability Expert]` → `agentic/lang/bash/review_roles/portability.md`
- `[Role: Process & Cleanup Expert]` → `agentic/lang/bash/review_roles/process_cleanup.md`

## Optional Verification (Step 2.4)

- Portability findings: `dash -n <script>`, `busybox sh -n <script>`, or `shellcheck --shell=sh <script>`; run under `busybox sh` in a container when available.
- Quoting findings: run with hostile arguments (spaces, `*`, newline, leading `-`) and stubbed commands on `PATH`.
- Cleanup findings: send `SIGINT` or `SIGTERM` mid-run, list leftover temp files and processes, and run the script twice in a row.

## Language-Specific Escalation Rules (Stage 3)

- A bashism in a script whose dialect is `posix-sh` or `busybox-ash` and that executes on its target is `CRITICAL`, because the script fails at runtime.
