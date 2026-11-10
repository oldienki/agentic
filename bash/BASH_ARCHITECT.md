# Bash/Shell Architecture Analysis Specifics

## 1. Entry Points, Libraries, and the Source Graph
* Identify entry points: scripts with a shebang and executable bit, files invoked by an installer, completions, and cron/systemd hooks. Entry points define the public surface; everything else is infrastructure.
* **Source graph:** Bash has no module system — `source`/`.` lines form the dependency graph and execute at load time. Map which scripts source which libraries (`*.inc.sh`, `lib/*.sh`) and in what order. Load order is the layering map: a library loaded later can silently override earlier functions and variables.
* **Side effects at source time:** distinguish libraries that only define functions from scripts that run top-level code when sourced. Record files that behave differently when sourced vs executed (`${BASH_SOURCE[0]}` / `$0` guards) — these dual-mode files are the equivalent of `pub` boundaries done poorly.
* **PATH-level interface:** scripts invoked by name rather than path depend on `PATH` composition and installation layout. Map which scripts assume sibling commands exist on `PATH` (e.g. a `git-foo` subcommand discovered by `git foo`).
* Define layer boundaries: CLI/entry-point layer, shared library layer, external-tool adapter layer.

## 2. Quoting, Expansion, and Data Flow
* **Word splitting and globbing:** unquoted expansions (`$var`, `$(cmd)`, backticks) are the primary correctness boundary. Map where raw user input, filenames, or command output flows unquoted into further commands.
* **Arrays vs strings:** record where lists are smuggled through whitespace-separated strings instead of `"${arr[@]}"` — the primitive-obsession equivalent.
* **Subshell boundaries:** `$(...)`, `( ... )`, and pipelines create subshells where variable mutations are lost. Map functions that "return" values via globals vs `echo`/command substitution vs `nameref` (`declare -n`) — each is a different API contract.
* **`eval` and indirection:** catalog `eval`, `${!var}` indirect expansion, and `printf -v`. `eval` hides control flow the way macros do in Rust — document every site and its input trust level.

## 3. State, Environment, and Mutation
* **Globals as state:** all non-local variables are global. Map naming conventions (`UPPER_CASE` vs `snake_case`), `local`/`declare` usage inside functions, and which globals form the de facto API between sourced files.
* **Exported environment:** `export` leaks state into every child process — an implicit broadcast channel. Record which variables are exported and which child commands consume them.
* **Persistent state:** map state files (lock files, config in `~/.config`, caches in `~/.cache`, PID files) and their lifecycle — creation, cleanup traps, staleness handling.
* **Mutation safety:** `set -u` (undefined vars), `readonly`, and `declare -r` are the immutability tools. Note where they are and are not used.

## 4. Error Handling and Control Flow
* **Exit-code discipline:** map `set -e`/`set -o pipefail`/`set -u` usage per script. The absence of `pipefail` means pipeline failures vanish — record which data-loss paths that opens.
* **`set -e` hazards:** failures inside conditionals, `$(...)` substitutions, and `&&`/`||` chains do not trigger `errexit` the same way. Document functions that rely on implicit error propagation vs explicit `|| return 1`/`exit` checks.
* **`trap` handlers:** catalog `EXIT`/`ERR`/`INT`/`TERM` traps — they are the `defer`/`Drop` analog. Check whether cleanup runs on every exit path and whether traps overwrite each other (only one `EXIT` trap per shell).
* **Error surfacing:** distinguish expected failures (nonzero return, sentinel output) from fatal `die`/`exit` paths. Flag `cmd || true` / `cmd || :` sites that swallow real errors.

## 5. Concurrency and Inter-Process Coordination
* **Background jobs:** map `cmd &`, `wait`/`wait -n`, `jobs`, and `disown`. Unwaited background jobs whose exit status is never checked are the fire-and-forget hazard.
* **Parallelism:** `xargs -P`, `parallel`, coprocs (`coproc`), and `&`-loops — record synchronization strategy and how failures in workers surface to the parent.
* **Locking:** `flock`, directory-based locks (`mkdir` atomicity), PID files. Check for TOCTOU on lock acquisition and stale-lock recovery.
* **Signal handling:** race windows between `trap` installation and the code it protects; background jobs that outlive their parent (`nohup`, `setsid`, `disown`).

## 6. External Tool Dependencies and Portability
* **Dependency surface:** inventory every external command invoked (`grep`, `sed`, `awk`, `jq`, `curl`, `gpg`, `openssl`, `git`). Each is a runtime dependency — check whether it is guarded by `command -v` or documented in the installer/README.
* **Portability assumptions:** GNU vs BSD userland differences (`sed -i`, `readlink -f`, `date`, `stat`), bash version features (`assoc arrays` need 4+, `wait -n` needs 4.3+), and `/bin/sh` vs `bash` shebang correctness.
* **Environment sensitivity:** `IFS`, `LANG`/`LC_*`, `PATH`, `CDPATH`, `BASH_ENV`/`ENV` — ambient variables that alter behavior. `env -i` or explicit `PATH` pinning marks hardened boundaries.
* **`$( )` vs backticks**, `[[ ]]` vs `[ ]`, `(( ))` vs `expr` — record the dialect each script commits to; mixing dialects within a file is an inconsistency signal.

## 7. Installer, Completion, and Shell-Integration Boundaries
* **Install/uninstall flows:** map what the installer writes (binaries, `PATH` edits in rc files, completions, config) and whether uninstall reverses it exactly. Asymmetric install/uninstall is a state-drift bug waiting to happen.
* **Idempotency:** installers should be safe to re-run. Check for append-without-dedup patterns in rc files and `mkdir`-without-check flows.
* **Completions:** `complete -F` functions, `_init_completion` helpers — they execute user-influenced code in the user's interactive shell; treat quoting there as a security boundary.
* **Prompt/rc hooks:** code injected into `PROMPT_COMMAND`, precmd hooks, or sourced from `.bashrc` runs on every prompt — performance and failure-isolation constraints apply.

## 8. Data Parsing and Boundaries
* **Line-oriented parsing:** `while read` loops, `IFS=` settings, `read -r` (backslash mangling without `-r`), and NUL-safety (`-d ''` for filenames) — the deserialization boundary.
* **Structured data:** `jq`/`yq` usage vs hand-rolled `sed`/`awk` parsing of JSON/YAML — the latter is a fragile coupling to output formats that can change.
* **Command output contracts:** scripts that parse `git`, `ls`, `ps` output couple to formats not guaranteed stable (`ls` is never parse-safe). Record which upstream contracts each parse relies on.

## 9. Observability and Debuggability
* **Logging:** `echo`/`printf` to stdout vs stderr separation — stdout is the data channel, stderr the log channel. Record scripts that mix them and break `$(...)` consumers.
* **Verbosity controls:** `--verbose`/`--quiet`/`--dry-run` flags and `VERBOSE` globals — the structured logging analog.
* **Tracing:** `set -x`/`PS4`, `bash -x`, `BASH_XTRACEFD` — how the system is debugged in production.
* **Test hooks:** environment variables or flags that alter behavior for testing (`TEST_MODE`, overridable command variables like `GIT="${GIT:-git}"`) — these are the dependency-injection seams.

## 10. Test Organization
* **Frameworks:** bats-core suites (`tests/*.bats` with `setup`/`teardown`, `run` assertions), shunit2, or ad-hoc assertion scripts. Map which library functions have direct coverage vs only end-to-end coverage.
* **Test isolation:** `BATS_TMPDIR`/temp dirs, `PATH` stubbing (fake commands earlier on `PATH`), and fixtures — how tests avoid mutating the real environment.
* **Coverage gaps:** identify sourced libraries with no tests, error paths never exercised, and installer/uninstaller flows only verified manually.
* **Assertion style:** `run` + `$status`/`$output` checks vs raw execution — flag tests that check exit codes but not output, hiding silent corruption.

## 11. Analysis Tools
* `shellcheck` — the primary linter; `-S error` for CI gates, plus `.shellcheckrc` for repo configuration.
* `shfmt -d` / `shfmt -l` — formatting consistency and drift detection.
* `bash -n` / `dash -n` — syntax and POSIX-mode parse checks.
* `bash -x` / `PS4='+ $LINENO: '` — execution tracing for control-flow mapping.
* `bats --tap` / `--count` — test suite inventory and TAP output for CI.
* `command -v` / `type -a` — dependency resolution audit; `env -i bash -c '...'` for minimal-environment verification.
* `strace -f -e trace=execve` — real subprocess/dependency discovery beyond static reading.
* `checkbashisms` (devscripts) — POSIX compliance for `/bin/sh` scripts.
