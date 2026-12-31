# Architecture Proposal: Correctness, CI, and Repository Hygiene

> **Note:** This proposal follows the workflow defined in [PROPOSAL.md](../../PROPOSAL.md).

- **Author:** Alexey Sudachan & Antigravity
- **Created:** 2026-12-31
- **Status:** implemented
- **Implemented:** 2026-12-31

## 1. Summary

Fix verified correctness defects in `agentic-lint.py`, Ghidra documentation, review guides, and presentation docs, and establish repository hygiene and automated test CI for `agentic/` itself.
This slice establishes a clean, CI-verified baseline before larger structural refactors begin.

## 2. Motivation

An audit of `agentic/` uncovered concrete defects that silently weaken verification or misdirect agents:

- `scripts/agentic-lint.py:309` fails to strip single-colon line suffixes (`file.py:42`) in `referenced_paths()`, causing validation staleness checks to miss commits modifying referenced files.
- `scripts/agentic-lint.py:402` infers Standard plan tier solely from `high` risk or presence of `## Scope`, silently downgrading a `normal`-risk Standard plan missing `## Scope` to Minor.
- `tools/ghidra/ghidra-mcp.py:114` and `:593` default exports to `docs/re-exports`, while `AGENTS.md:51`, `REARCHITECT.md:21,37`, `GHIDRA.md:133-134`, and `skills/ghidra/SKILL.md:19` reference `re-exports/`.
- `GHIDRA.md:66` instructs agents to call `list_binaries`, whereas the real `pyghidra-mcp` tool is `list_project_binaries`.
- `lang/rust/REVIEW.md:170` and `lang/fs/REVIEW.md:170` end with unclosed fenced code blocks.
- `.github/workflows/ghidra-mcp.yml:5` triggers only on `main` even though the repository default branch is `master`, and no GitHub Actions workflow runs the unit test suites (`just test`).
- `agentic/` lacks `.gitignore` (allowing `__pycache__/` to dirty the repo) and `docs/NOTES.md` (recording framework-specific development rules).

## 3. Current Architecture

- `scripts/agentic-lint.py` parses Markdown headers, sections, and path tokens to validate workflow documents and Git-backed proposal validation freshness.
- `templates/plan.md` defines seven metadata fields (`Branch`, `Base Commit`, `Owner`, `Status`, `Risk Tier`, `Verification Tier`, `Last Update`), verified by `TestTemplatesMatchLinter.test_plan_template` in `scripts/tests/test_agentic_lint.py`.
- `GHIDRA.md`, `REARCHITECT.md`, `AGENTS.md`, and `skills/ghidra/SKILL.md` document Ghidra reverse-engineering workflows backed by `tools/ghidra/ghidra-mcp.py`.
- `.github/workflows/` contains three Docker image publishing workflows (`deepdive-engines.yml`, `ghidra-mcp.yml`, `presentation-marp.yml`) and zero test-execution workflows.

## 4. Proposed Changes

### Structural changes
- Add `.gitignore` at the `agentic/` root ignoring `__pycache__/`, `*.py[cod]`, `.pytest_cache/`, `.cache/`, and `project/`.
- Add `docs/NOTES.md` documenting `agentic/`'s own engineering constraints (Python 3.11+ stdlib only, no `pyproject.toml`, test runner commands, `agentic-lint.py` check command, English docs, `master` default branch).
- Add `.github/workflows/ci.yml` running all four `unittest` suites (`scripts/tests`, `tools/presentation/tests`, `tools/deepdive/tests`, `tools/ghidra/tests`) and `python3 scripts/agentic-lint.py check --root . --strict` on pushes (`main`, `master`) and pull requests.

### Data and type changes
- Add an explicit `Tier` metadata field (`standard` | `minor`) to `templates/plan.md`, `WORKFLOW.md` (Plan Lifecycle), and `PLAN_FIELDS` in `scripts/agentic-lint.py`.
- In `scripts/agentic-lint.py`:
  - Update `referenced_paths()` to strip trailing `:line` / `:line-line` / `:line:col` suffixes (preserving Windows-style or scheme prefixes safely, and stripping only numeric line/column suffixes).
  - Update `check_plans()` to validate `Tier` (`standard` or `minor`; error if invalid or if `high:*` risk pairs with `minor`). For backwards compatibility with legacy plans lacking `Tier`, emit a warning and infer Standard tier when `high` risk OR any Standard-only section (`Scope`, `Architecture & Technical Blueprint`, `Testing Strategy`, `Dependencies`, `Acceptance Criteria`, `Discovered Gotchas & Constraints`) is present.

### Documentation and CI fixes
- Standardize Ghidra export paths on `docs/re-exports/` in `AGENTS.md`, `REARCHITECT.md`, `GHIDRA.md` (including report template links `../re-exports/INDEX.md` and `../re-exports/types.h`), and `skills/ghidra/SKILL.md`.
- Replace `list_binaries` with `list_project_binaries` in `GHIDRA.md:66`.
- Close the trailing code fence in `lang/rust/REVIEW.md` and `lang/fs/REVIEW.md`.
- Update `.github/workflows/ghidra-mcp.yml` push trigger to `branches: [main, master]`.

## 5. Trade-offs

### Benefits
- Proposal staleness checks catch commits to files cited as `path/to/file.py:42`.
- Standard plans missing `## Scope` are never silently downgraded to Minor.
- Legacy plans without `Tier` still lint without hard failure (warning only) while still getting stronger Standard-section detection.
- Every push and PR runs all unit test suites and strict document linting automatically.
- Ghidra documentation matches `ghidra-mcp.py` defaults and actual `pyghidra-mcp` MCP tool names.

### Costs and Risks
- Existing host repositories running `agentic-lint.py --strict` against an active legacy plan lacking `Tier` will see a warning until `Tier` is added. Mitigation: clear warning message explaining how to add `- **Tier:** standard` or `minor`.
- Host repositories that already created a root `re-exports/` folder need either `.ghidra.json` (`"exports_dir": "re-exports"`) or a folder move. Mitigation: `ghidra-mcp.py` already defaulted to `docs/re-exports`, so new setups were already writing there.

### Alternatives Considered
- **Make missing `Tier` an immediate error:** Rejected because active plans in existing host repositories would fail abruptly before updating from the new template.
- **Change `ghidra-mcp.py` default to root `re-exports/`:** Rejected because keeping generated reverse-engineering artifacts under `docs/re-exports/` next to `docs/re-notes/` avoids cluttering the repository root and matches existing `ghidra-mcp.py` behavior and tests.

## 6. Implementation Plan

Execute via `agentic/WORKFLOW.md` (Standard change plan in `project/PLAN_correctness_ci_and_hygiene.md`, High-Risk Category: `public-api,deployment`).

1. **Task 1: Fix `agentic-lint.py` path extraction and plan `Tier` validation**
   - **Goal:** Strip `:line` suffixes in `referenced_paths()`, add `Tier` metadata validation with legacy-plan warning fallback in `check_plans()`, and update `templates/plan.md` and `WORKFLOW.md`.
   - **Files to touch:** `scripts/agentic-lint.py`, `scripts/tests/test_agentic_lint.py`, `templates/plan.md`, `WORKFLOW.md`.
   - **Approach:** Add a regex helper stripping `:123`, `:123-145`, or `:123:45` suffixes in `referenced_paths()`. Add `"Tier"` to `PLAN_FIELDS` and `templates/plan.md` and document it in `WORKFLOW.md` Plan Lifecycle. In `check_plans()`, validate explicit `Tier` values and `high`-risk compatibility; when absent, emit a warning and infer Standard if `high` risk or any Standard-only section exists.
   - **Tips and hints:** Keep `TestTemplatesMatchLinter.test_plan_template` passing by updating `PLAN_FIELDS` and `templates/plan.md` together. Update `plan_text()` helper in `test_agentic_lint.py` to support explicit `tier` and `tier=None` (legacy) cases.
   - **References:** `scripts/agentic-lint.py:303-321`, `scripts/agentic-lint.py:365-410`, `scripts/tests/test_agentic_lint.py:44-60`, `templates/plan.md:1-15`.

2. **Task 2: Fix Ghidra doc drift and unclosed review fences**
   - **Goal:** Align `docs/re-exports/` and `list_project_binaries`, and close trailing fences in Rust/F# `REVIEW.md`.
   - **Files to touch:** `AGENTS.md`, `REARCHITECT.md`, `GHIDRA.md`, `skills/ghidra/SKILL.md`, `lang/rust/REVIEW.md`, `lang/fs/REVIEW.md`.
   - **Approach:** Replace `re-exports/` references with `docs/re-exports/` (and `../../re-exports/` in `GHIDRA.md` report template with `../re-exports/`, since reports live in `docs/re-notes/`). Replace `list_binaries` with `list_project_binaries` in `GHIDRA.md:66`. Append closing triple backticks to `lang/rust/REVIEW.md` and `lang/fs/REVIEW.md`.
   - **Tips and hints:** Verify with a quick script that no unclosed fenced code blocks remain in `lang/*/REVIEW.md` and no `re-exports/` references lack the `docs/` prefix (except relative `../re-exports/`).
   - **References:** `tools/ghidra/ghidra-mcp.py:114`, `GHIDRA.md:66,133-134`, `lang/rust/REVIEW.md:160-170`, `lang/fs/REVIEW.md:160-170`.

3. **Task 3: Add `.gitignore`, `docs/NOTES.md`, fix `ghidra-mcp.yml`, and add `ci.yml`**
   - **Goal:** Keep bytecode/caches out of Git, document `agentic/` project overrides, fix Ghidra image workflow branch trigger, and run unit tests + document lint in GitHub Actions.
   - **Files to touch:** `.gitignore`, `docs/NOTES.md`, `.github/workflows/ghidra-mcp.yml`, `.github/workflows/ci.yml`.
   - **Approach:** Create `.gitignore` for Python bytecode, caches, and local `project/`. Write `docs/NOTES.md` following `STYLE.md` with exact `unittest` and `agentic-lint.py` verification commands. Update `ghidra-mcp.yml` to `branches: [main, master]`. Create `ci.yml` using `actions/checkout@v4` and `actions/setup-python@v5` (Python 3.11) to execute all four `unittest` suites and `python3 scripts/agentic-lint.py check --root . --strict`.
   - **Tips and hints:** Run all commands listed in `ci.yml` locally to confirm zero dependencies beyond stdlib Python 3.11+. Validate YAML syntax cleanly.
   - **References:** `Justfile:42-68`, `.github/workflows/deepdive-engines.yml`, `.github/workflows/ghidra-mcp.yml`.

## 7. Implementation Guidance

- **Approach rationale:** Grouping correctness bugs, repository hygiene, and test CI into Slice 1 gives every subsequent slice automated test protection and accurate document linting before refactoring larger workflows.
- **Prerequisites:** Understand `scripts/agentic-lint.py` parsing helpers (`header_fields`, `headings`, `referenced_paths`), `TestTemplatesMatchLinter`, and `Justfile` test discovery paths.
- **Tips and hints:** Always run Git commands inside `agentic/` (`git -C agentic ...`). Run `just -f agentic/Justfile test` from any directory (`just` sets working directory to the Justfile's directory). Never introduce third-party Python dependencies.
- **Reference material:**
  - `docs/ARCHITECTURE.md` — current component map and architectural debt.
  - `docs/SKETCH.md` — Slice 1 scope and constraints.
  - `scripts/agentic-lint.py` — linter implementation.
  - `scripts/tests/test_agentic_lint.py` — existing linter test suite and `Repo` test fixture.

## 8. Testing Strategy

- **Unit tests (`scripts/tests/test_agentic_lint.py`):**
  - Happy path: explicit `Tier: standard` and `Tier: minor` plans pass; `src/app.py:42` and `src/app.py:10-20` references trigger staleness warnings when `src/app.py` changes.
  - Edge cases: legacy plan without `Tier` emits warning only and infers Standard when any Standard-only section (for example, `Acceptance Criteria`) is present without `Scope`; `file.py:10:5` column suffixes strip cleanly; non-numeric colons (such as URLs) stay ignored.
  - Negative cases: unknown `Tier` value fails with error; `high:*` risk with `Tier: minor` fails with error; `Tier: standard` plan missing `Scope` fails with error.
- **Integration / regression checks:**
  - Run all four unit test suites via `just -f agentic/Justfile test`.
  - Run `python3 agentic/scripts/agentic-lint.py check --root agentic --strict`.
  - Validate YAML syntax of `.github/workflows/ci.yml` and `.github/workflows/ghidra-mcp.yml`.
  - Verify balanced code fences across `lang/*/REVIEW.md` and clean `docs/re-exports/` consistency.
- **Invariant checks:**
  - `TestTemplatesMatchLinter` confirms `templates/plan.md` matches `PLAN_FIELDS` and `PLAN_SECTIONS_STANDARD`.
  - All scripts remain Python 3.11+ stdlib only.

## 9. Open Questions

None.

## Validation Record

- **Validated:** 2026-12-31 @ `45e362b` (body `sha256:733d28d808a0`)
- **Findings:** 1 critical, 0 warning, 0 note — all resolved
  - `critical` (#1): `PRESENTATION.md:122` already wraps `![alt](assets/diagram.png)` in inline backticks; removed the false claim and unnecessary `PRESENTATION.md` edit from Sections 2, 4, and 6.
