# Architecture Proposal: Tooling Hardening and Project Bootstrap

> **Note:** This proposal follows the workflow defined in [PROPOSAL.md](../../../PROPOSAL.md).

- **Author:** Alexey Sudachan & Antigravity
- **Created:** 2026-12-31
- **Status:** implemented
- **Implemented:** 2026-12-31

## 1. Summary

Harden `tools/ghidra/ghidra-mcp.py`, `tools/presentation/presentation.py`, `tools/deepdive/deepdive.py`, and `Justfile` against root-owned container artifacts, silent global MCP config overwrites, unbounded Docker hangs, and undocumented external publish scripts.
Add stale-symlink pruning (`--prune`) to `scripts/link-skills.py` and an idempotent `scripts/bootstrap.py` CLI (with `Justfile` recipe) for onboarding host repositories.

## 2. Motivation

- `tools/ghidra/ghidra-mcp.py` runs containers without `--user uid:gid` while `tools/ghidra/Dockerfile` declares `USER root`, causing `.cache/ghidra/` and `docs/re-exports/` files on Linux hosts to be owned by `root`.
- `ghidra-mcp.py connect` overwrites the global `ghidra` key in `~/.gemini/config/mcp_config.json` (and `~/.claude.json` in `user` scope) silently when switching projects.
- `tools/presentation/presentation.py` and `tools/deepdive/deepdive.py` invoke `subprocess.run(cmd)` for Docker builds/renders without any timeout, violating `lang/python/review_roles/reliability.md`.
- `Justfile` invokes an undocumented external command `git-docker-publish` and hardcodes `ghcr.io/oldienki/deepdive-{{engine}}:latest` in `publish-deepdive-image`.
- `scripts/link-skills.py` leaves stale or broken symlinks in `.claude/skills/` when skills are renamed or removed, and onboarding a new repository requires five manual steps.

## 3. Current Architecture

- `tools/ghidra/ghidra-mcp.py` manages persistent Streamable HTTP containers (`cmd_up`) and lock-guarded helper runs (`run_helper_with_lock_guard`), tested in `tools/ghidra/tests/test_ghidra_mcp.py`.
- `tools/presentation/presentation.py` and `tools/deepdive/deepdive.py` run Docker containers with `--user uid:gid` and `-e HOME=/tmp` via `run_engine_container()`, tested in `tools/presentation/tests/test_presentation.py` and `tools/deepdive/tests/test_deepdive.py`.
- `scripts/link-skills.py` registers `skills/` in `.agents/skills.json` and symlinks into `.claude/skills/`, tested in `scripts/tests/test_link_skills.py`.
- `Justfile` provides `test`, `lint-docs`, `lint-self`, `link-skills`, and Docker build/publish recipes.

## 4. Proposed Changes

### Ghidra container hardening (`tools/ghidra/ghidra-mcp.py`)
- Pass `--user <uid>:<gid>` and `-e HOME=/tmp` (when `os.getuid`/`os.getgid` are available) in both `cmd_up()` and `run_helper_with_lock_guard()`.
- In `connect_agy()` and `connect_claude()` (when `scope == "user"`), emit a clear `[warn]` to stderr whenever an existing entry under `server_name` points to a different URL, recommending `--server-name` and `--port` for multi-project setups.

### Subprocess timeouts (`tools/presentation/presentation.py`, `tools/deepdive/deepdive.py`)
- Add configurable Docker timeouts:
  - `presentation.py`: `DEFAULT_DOCKER_TIMEOUT = 600` (overridable via `PRESENTATION_DOCKER_TIMEOUT` env var or `--timeout <secs>`; `0` disables timeout; `watch` command uses `timeout=None`).
  - `deepdive.py`: `DEFAULT_DOCKER_TIMEOUT = 1800` (overridable via `DEEPDIVE_DOCKER_TIMEOUT` env var or `--timeout <secs>`; `0` disables timeout).
- Catch `subprocess.TimeoutExpired`, print a clear `[error]` message to stderr, and return exit code `124`.

### Portable `Justfile`
- Replace `git-docker-publish` with standard `docker push` (configurable via `DOCKER_PUSH_CMD` env var, defaulting to `docker push`).
- Parameterize DeepDive image tag with `deepdive_image_prefix := env_var_or_default("DEEPDIVE_IMAGE_PREFIX", "ghcr.io/oldienki/deepdive")`.
- Add `bootstrap` recipe calling `scripts/bootstrap.py`.

### Skill pruning & project bootstrap (`scripts/link-skills.py`, `scripts/bootstrap.py`)
- Add `--prune` flag to `scripts/link-skills.py`: removes symlinks in `.claude/skills/` that point into `skills_src` (including broken symlinks whose raw/resolved target is inside `skills_src`) when no matching `<name>/SKILL.md` exists anymore. Never deletes unrelated symlinks or regular directories.
- Create `scripts/bootstrap.py` (stdlib only):
  - Idempotently creates or updates `AGENTS.md` symlink pointing to `agentic/AGENTS.md` (relative when inside workspace, preserving existing non-matching regular files with a warning).
  - Runs `link-skills.py` (`--workspace`, `--client`, `--prune`).
  - Creates `project/` directory if missing and checks `git check-ignore -q project/` (warning with global gitignore guidance if untracked and unignored).
  - Optionally creates a minimal starter `docs/NOTES.md` when `--init-notes` is passed (never overwriting an existing file).
- Document `bootstrap` and `--prune` in `README.md`.

## 5. Trade-offs

### Benefits
- Host-owned files on Linux across all three Docker tools (Ghidra, Presentation, DeepDive).
- Bounded execution prevents runaway Chromium/TTS containers from hanging agent sessions indefinitely.
- `Justfile` publish targets work anywhere with standard `docker push` without custom local scripts.
- Single-command idempotent onboarding (`just -f agentic/Justfile bootstrap`) and clean stale-skill pruning.

### Costs and Risks
- `ghidra-mcp.py` passing `--user uid:gid` requires `HOME=/tmp` so Java/Ghidra preferences write to a writable directory inside the container. Mitigation: set `-e HOME=/tmp` identically to `presentation.py` and `deepdive.py`.
- `--prune` must never delete a user's own custom skill symlink in `.claude/skills/`. Mitigation: strictly check that the symlink target resolves inside `skills_src` before unlinking, verified with negative unit tests.

### Alternatives Considered
- **Hard-fail on global MCP config overwrite in `ghidra-mcp.py connect`:** Rejected because re-connecting a project on a new port is a normal workflow; warning clearly to stderr informs the user without breaking scripted re-runs.

## 6. Implementation Plan

Execute via `agentic/WORKFLOW.md` (Standard change plan in `project/PLAN_tooling_hardening_and_bootstrap.md`, High-Risk Category: `public-api,deployment`).

1. **Task 1: Harden `ghidra-mcp.py` (`--user uid:gid`, `-e HOME=/tmp`, global MCP overwrite warning)**
   - **Goal:** Run Ghidra server and helper containers as host UID/GID with `HOME=/tmp`, and warn on cross-project URL overwrite in global MCP configs.
   - **Files to touch:** `tools/ghidra/ghidra-mcp.py`, `tools/ghidra/tests/test_ghidra_mcp.py`.
   - **Approach:** Add helper `_docker_user_args()` returning `["--user", f"{uid}:{gid}", "-e", "HOME=/tmp"]` when POSIX UID/GID APIs exist; include it in `cmd_up()` and `run_helper_with_lock_guard()`. Warn on stderr in `connect_agy()` and user-scoped `connect_claude()` when replacing an existing key with a different URL. Add Triad tests.
   - **Tips and hints:** Check existing `test_ghidra_mcp.py` assertions on `docker run` argv indices so tests stay resilient.
   - **References:** `tools/ghidra/ghidra-mcp.py:204-260,315-345,500-525`, `tools/ghidra/tests/test_ghidra_mcp.py`.

2. **Task 2: Add configurable Docker timeouts to `presentation.py` and `deepdive.py`**
   - **Goal:** Bound non-interactive Docker container invocations with configurable timeouts and clean exit code `124` on timeout.
   - **Files to touch:** `tools/presentation/presentation.py`, `tools/presentation/tests/test_presentation.py`, `tools/deepdive/deepdive.py`, `tools/deepdive/tests/test_deepdive.py`.
   - **Approach:** Add `resolve_docker_timeout()` reading CLI `--timeout` / env var / default (returning `None` for `0` or interactive `watch`). Pass `timeout=` to `subprocess.run(cmd, timeout=...)`, catch `subprocess.TimeoutExpired`, print error to stderr, return `124`. Add unit tests mocking `subprocess.run` timeout and checking timeout forwarding.
   - **Tips and hints:** Keep `watch` mode in `presentation.py` un-timed (`timeout=None`).
   - **References:** `tools/presentation/presentation.py:140-195`, `tools/deepdive/deepdive.py:195-245`.

3. **Task 3: Add `--prune` to `link-skills.py`, create `scripts/bootstrap.py`, and clean up `Justfile` and `README.md`**
   - **Goal:** Prune stale skill symlinks safely, add idempotent project bootstrap CLI, replace `git-docker-publish` with configurable `docker push`, and update `README.md`.
   - **Files to touch:** `scripts/link-skills.py`, `scripts/tests/test_link_skills.py`, `scripts/bootstrap.py`, `scripts/tests/test_bootstrap.py`, `Justfile`, `README.md`.
   - **Approach:** Implement `--prune` in `link-skills.py` checking symlink targets against `skills_src`. Implement `scripts/bootstrap.py` with idempotent `AGENTS.md` symlink, skill linking (`--prune`), `project/` creation + `git check-ignore` check, and optional `--init-notes`. Update `Justfile` (`docker_push`, `deepdive_image_prefix`, `bootstrap`) and `README.md`. Write full Triad tests in `test_link_skills.py` and `test_bootstrap.py`.
   - **Tips and hints:** Verify `just -f Justfile test` and `just -f Justfile lint-self` both pass cleanly.
   - **References:** `scripts/link-skills.py`, `scripts/tests/test_link_skills.py`, `Justfile`, `README.md`.

## 7. Implementation Guidance

- **Approach rationale:** Hardening host CLIs and eliminating manual setup friction completes the operational reliability of `agentic/` across Linux hosts and multi-project workspaces.
- **Prerequisites:** Familiarity with `unittest.mock` patterns in `test_ghidra_mcp.py`, `test_presentation.py`, `test_deepdive.py`, and `test_link_skills.py`.
- **Tips and hints:** Keep all code stdlib-only Python 3.11+. Do not invoke real Docker in unit tests.
- **Reference material:**
  - `tools/ghidra/tests/test_ghidra_mcp.py` — fake Docker harness.
  - `scripts/tests/test_link_skills.py` — symlink test patterns.

## 8. Testing Strategy

- **Unit tests:**
  - `tools/ghidra/tests/test_ghidra_mcp.py`: verify `--user` and `HOME=/tmp` passed in `up` and lock-guarded helper runs; verify warning emitted on conflicting global URL overwrite and silent when URL matches.
  - `tools/presentation/tests/test_presentation.py` & `tools/deepdive/tests/test_deepdive.py`: verify default/env/CLI timeout forwarding, `0` disables timeout, `watch` uses `None`, and `TimeoutExpired` returns `124` with stderr message.
  - `scripts/tests/test_link_skills.py`: verify `--prune` removes stale/broken symlinks pointing into `skills_src` while preserving custom external symlinks and regular directories.
  - `scripts/tests/test_bootstrap.py`: verify happy path (fresh workspace), idempotency (second run clean), `--init-notes` creates once without overwriting, conflicting regular `AGENTS.md` preserved with warning, and `git check-ignore` warning when `project/` is unignored.
- **Final gate:** `just -f Justfile test`, `just -f Justfile lint-self`, `python3 scripts/agentic-lint.py check --root . --strict`.

## 9. Open Questions

None.

## Validation Record

- **Validated:** 2026-12-31 @ `aee3fbe` (body `sha256:4a1ac1ffc979`)
- **Findings:** 0 critical, 0 warning, 0 note — validated clean (verified `ghidra-mcp.py`, `presentation.py`, `deepdive.py`, `link-skills.py`, `Justfile`, and test suites).
