# Python Architecture Analysis Specifics

## 1. Packaging, Entry Points, and Module Boundaries
* Inspect `pyproject.toml`, `setup.cfg`, or stdlib-only script layout (`docs/NOTES.md` declares whether the repository is a package or a stdlib script collection).
* Identify entry points: `[project.scripts]`, `__main__.py`, CLI scripts, ASGI/WSGI apps, and background worker launchers.
* Separate public modules and `__all__` exports from private `_internal` helpers. Record layering: CLI/transport edge, domain orchestration, I/O/subprocess adapters.
* **Import-time side effects:** Flag top-level code that reads environment variables, creates files, opens sockets, or spawns processes on import.

## 2. Typing, Contracts, and Serialization Boundaries
* Identify typed domain models (`@dataclass(frozen=True)`, `Enum`, `Protocol`, `TypedDict`, `NewType`) vs loose `dict[str, Any]` payloads.
* Map serialization boundaries: `json`, `tomllib`, `pydantic`, `yaml.safe_load`, `struct` — separate external DTO parsing and validation at the edge from internal domain objects.
* Check type-checker strictness (`mypy` / `pyright` config) and `from __future__ import annotations` usage.

## 3. Subprocess, Shell, and External Tool Boundaries
* Inventory every `subprocess.run`, `subprocess.Popen`, `asyncio.create_subprocess_exec`, and external binary dependency (`docker`, `git`, `qemu`, `ssh`, `ffmpeg`).
* Verify argument lists (never `shell=True` with interpolated variables), `--` option separators, `shlex.quote` on generated scripts, and explicit `check=True` or exit-code inspection.
* Map environment and working-directory contracts (`env=`, `cwd=`, `PATH` assumptions) and stdout-data vs stderr-log separation.

## 4. Concurrency, Async, and Resource Lifecycles
* Identify the concurrency model: synchronous single-threaded, `threading`, `concurrent.futures`, `multiprocessing`, or `asyncio`.
* Trace ownership and deterministic cleanup for every external resource: `with` / `contextlib.ExitStack`, child processes (`Popen` + `terminate`/`kill`/`wait`), temp files/dirs, sockets, serial ports, containers, VMs, mounts, and network namespaces.
* Check signal handling (`SIGINT`/`SIGTERM`), `atexit` limits, and whether shutdown paths reclaim every child process and lock.

## 5. Error Handling, Timeouts, and Resilience
* Distinguish domain exception hierarchies from CLI-edge `sys.exit` and exit-code mapping. Library modules must raise typed exceptions rather than calling `sys.exit`.
* Verify every external I/O operation (network, subprocess, serial, polling loop) sets explicit bounded timeouts and uses `time.monotonic()` rather than wall-clock `time.time()` for deadlines.
* Document retry/backoff policies and idempotency guarantees across partial failures.

## 6. Data Layer, Configuration, and Persistence
* Map configuration loading order (CLI flags > environment variables > project config files > defaults) and schema validation at startup.
* Trace persistent state: SQLite/ORM sessions, lock files, atomic temp-file + `os.replace` writes, and content-addressed SHA256 caches.
* Verify path containment (`Path.resolve().relative_to(root)`) wherever user or config paths map onto the host filesystem or container mounts.

## 7. Native Extensions, FFI, and Performance Boundaries
* Map native bindings (`ctypes`, `cffi`, `PyO3`, Cython, C extensions) and closed-source SDK libraries (link `docs/re-notes/` and `docs/re-exports/` when applicable).
* Note GIL constraints and performance-critical hot paths offloaded to native code or dedicated Rust/Go binaries.

## 8. Observability and CLI Ergonomics
* Document `logging` configuration, structured log formats, verbosity controls (`--verbose`/`--quiet`), and machine-readable output modes (`--format json`).
* Verify deterministic exit codes (for example, `0` clean, `1` check/runtime failure, `2` usage/config error, `124` timeout).

## 9. Test Organization
* Identify test runners (`pytest`, stdlib `unittest`), test tiers (unit, integration, container/VM, HIL per `docs/TESTING_NOTES.md`), and fake/stub collaborator boundaries (fake Docker/Git/clock/filesystem).
* Check for `-W error::ResourceWarning` coverage and isolation from host state.

## 10. Analysis Tools
* `ruff check` & `ruff format --check` — Linting and formatting consistency.
* `mypy .` — Static type and contract verification.
* `pytest --cov` / `python3 -m unittest discover` — Test execution and coverage.
* `pip check` & `pip-audit` — Dependency consistency and vulnerability audit (for packaged projects).
* `python3 -X tracemalloc` / `cProfile` / `py-spy` — Memory leak and CPU hotspot profiling.
