# Python Code Review Supplement

> **Note:** Read [REVIEW.md](../../REVIEW.md) first for the 3-stage workflow, report templates, metadata headers, severity escalation rules, parallel mode ([REVIEW_AGENTS.md](../../REVIEW_AGENTS.md)), and Phase 5 integration.

## Baseline Assumptions

- The target code already passes the project's formatter, linter, and type checker (by default `ruff format`, `ruff check`, `mypy`; `docs/NOTES.md` or `docs/TESTING_NOTES.md` may override them).
- Focus on process and shell safety, resource lifecycle, reliability of external I/O, and architecture.

## Multi-Language Boundary Note

When Python invokes, generates, or parses the output of a script in another language (for example, Bash/POSIX `sh`), add one `[Role: Process & Shell Safety Expert]` task for that boundary checking argument passing, exit-code handling, and output parsing on both sides.

## Stage 1: Role Trigger Table

| Diff Trigger / Modifiers | Assigned Role | Role Guideline File |
| :--- | :--- | :--- |
| `subprocess`, `os.system`, `os.exec*`, `shlex`, `shell=True`, command lists built from variables, `env=`, generated shell or config text, `eval`/`exec`, `pickle`/`yaml.load` on external data | `[Role: Process & Shell Safety Expert]` | `agentic/lang/python/review_roles/process_shell.md` |
| `Popen`, `with`/`contextlib`, `ExitStack`, `atexit`, `signal`, `tempfile`, sockets, file handles, containers, VMs, network interfaces, mounts, background workers, `try`/`finally` | `[Role: Resource Lifecycle Expert]` | `agentic/lang/python/review_roles/resource_lifecycle.md` |
| `timeout=`, `time.sleep`, polling loops, retries, serial/socket/HTTP I/O, `threading`, `asyncio`, `concurrent.futures`, queues, wall-clock vs monotonic time, state machines over external devices | `[Role: Reliability & External I/O Expert]` | `agentic/lang/python/review_roles/reliability.md` |
| New modules or packages, public functions and classes, `Protocol`/ABC, `dataclass`, exception hierarchies, CLI arguments and exit codes, config schemas, import-time side effects, dependency additions | `[Role: Principal Python Architect]` | `agentic/lang/python/review_roles/architecture.md` |

### Example `REVIEW_PLAN.md`

```markdown
# Review Plan

- [ ] **[Role: Process & Shell Safety Expert]** Audit command construction in `tool/runner.py`
- [ ] **[Role: Resource Lifecycle Expert]** Check child process and temp directory cleanup in `tool/runner.py`
- [ ] **[Role: Reliability & External I/O Expert]** Check serial read timeouts and retry policy in `tool/console.py`
- [ ] **[Role: Principal Python Architect]** Evaluate the new driver interface in `tool/drivers/base.py`
```

## Stage 2: Role File Map (Step 2.1)

- `[Role: Process & Shell Safety Expert]` → `agentic/lang/python/review_roles/process_shell.md`
- `[Role: Resource Lifecycle Expert]` → `agentic/lang/python/review_roles/resource_lifecycle.md`
- `[Role: Reliability & External I/O Expert]` → `agentic/lang/python/review_roles/reliability.md`
- `[Role: Principal Python Architect]` → `agentic/lang/python/review_roles/architecture.md`

## Optional Verification (Step 2.4)

- Injection or quoting findings: call the function with hostile arguments (spaces, `;`, `$()`, leading `-`) in a unit test with a stubbed executable.
- Lifecycle findings: run tests with `-W error::ResourceWarning`, or interrupt with `SIGINT` and inspect leftover processes and temp files.
- Reliability findings: stub the external endpoint to hang or fail and verify timeout and error paths.
- Concurrency findings: repeat affected tests (`pytest --count` with `pytest-repeat`, or a shell loop).
