# BASH_WORKFLOW.md

> **Note:** This file provides the Bash-specific commands for Phase 4 of [WORKFLOW.md](../../WORKFLOW.md). Read `WORKFLOW.md` first.

## 4.0 Map the Change to a Gate

- **Fast gate:** The change touches one script and adds or changes no function sourced by other scripts, no shared library (`*.inc.sh`, `lib/*.sh`), and no installer/dependency manifest.
- **Dependency gate:** The change adds or changes a function or variable in a sourced library, a script more than one other script sources or invokes, an installer/uninstaller, or a pinned tool version.
- **Final gate:** The change is repository-wide, or the task is the plan's last task.

Bash scripts compose by sourcing and subprocess calls. Record every new `source`/`.` line and every new external command dependency in the Execution Log's Changes & Decisions field.

## 4.1 Code Formatting
Format the **affected scripts** with `shfmt`. Treat a missing `shfmt` binary as an Environment failure, not an Implementation failure:
```bash
command -v shfmt || go install mvdan.cc/sh/v3/cmd/shfmt@latest
shfmt -i 4 -w <affected_files>
```

## 4.2 Run Syntax Check
Run a parse check on every changed script under every gate — this catches errors `shellcheck` misses on non-POSIX constructs:
```bash
bash -n <affected_files>
```
For scripts that must remain POSIX-compatible (e.g. `.sh` files run under `dash`/`sh`), also check with `dash`:
```bash
dash -n <affected_files>
```

## 4.3 Run Tests
Under the Fast gate, run the test files covering the **affected script** only:
```bash
bats tests/<affected_test>.bats
```
Check `bats` availability before running; treat a missing binary as an Environment failure:
```bash
command -v bats || echo "bats-core not installed"
```
Under the Dependency gate and the Final gate, run the full suite:
```bash
bats tests/
```
When no bats suite exists, exercise the changed script directly: run its happy-path invocation plus at least one expected-failure invocation, and record the commands and exit codes in the Execution Log's Verification field.

## 4.4 Run Lint
Run `shellcheck` on the **affected scripts** under every gate, matching the script's declared dialect:
```bash
shellcheck -S error <affected_files>
```
If the repository pins a severity or disables specific checks in `.shellcheckrc` or `# shellcheck` directives, use the repository's configuration. Run a full lint under the Dependency gate and the Final gate:
```bash
shellcheck -S error $(git ls-files '*.sh' '*.bash' '*.inc.sh' 2>/dev/null; git ls-files | xargs -I{} sh -c 'head -c20 "{}" | grep -l "^#!.*bash" {}' 2>/dev/null)
```
Or simply lint every script the repository declares as a shell script. Record the exact file set used in the Verification field.

## 4.5 Run Dependency Check
Under the Dependency gate, verify every external command the script invokes is either documented as a requirement or guarded:
```bash
grep -oE 'command -v [a-zA-Z0-9_-]+' <affected_files> | sort -u
```
New unguarded external commands (e.g. `jq`, `curl`, `gpg`, `openssl`) are an architectural decision — record them in the plan and confirm the installer or README declares them.

## 4.6 Run Integration Check
Under the Dependency gate and the Final gate, verify sourced libraries still load and installer flows still run. Source each changed library in a clean shell and confirm no side effects fire at load time:
```bash
env -i bash -c 'set -e; source ./<library>.sh; echo "load-ok"'
```
Run the installer/uninstaller in a sandbox (`bash -x`, a temp `PATH`, or a container) when the change touches installation paths. Never run an installer against the real environment just for verification unless the plan explicitly requires it.

## 4.7 Final Project Check
Before Phase 5 archives the plan, run the complete project check regardless of which scripts the plan touched:
```bash
shfmt -i 4 -l .
bash -n <all_scripts>
shellcheck -S error <all_scripts>
bats tests/
```
Substitute the project's declared formatting options and file list where they differ.

## 4.8 Suppression Rule
Do not suppress findings with `# shellcheck disable=...` unless there is a justified reason documented in the plan file. When suppression is justified, scope it to the single line and the single check affected.
