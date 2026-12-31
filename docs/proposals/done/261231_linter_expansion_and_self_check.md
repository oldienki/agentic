# Architecture Proposal: Linter Expansion and Framework Self-Check

> **Note:** This proposal follows the workflow defined in [PROPOSAL.md](../../../PROPOSAL.md).

- **Author:** Alexey Sudachan & Antigravity
- **Created:** 2026-12-31
- **Status:** implemented
- **Implemented:** 2026-12-31

## 1. Summary

Expand `scripts/agentic-lint.py` with template placeholder detection, full sketch metadata/naming checks, `docs/ARCHITECTURE.md` staleness checks, `docs/upstream/*.md` checks, file-relative path resolution in proposal validation, `--format json` output, and a `--self` mode that validates `agentic/` itself (internal links, balanced code fences, skill registration/frontmatter, review supplements, role schemas, and template parity).
Wire `agentic-lint.py --self --strict` into `Justfile` and `.github/workflows/ci.yml`.

## 2. Motivation

- `scripts/agentic-lint.py` currently checks only `doc-links`, `proposals`, `validation`, `plans`, and partial `sketches`, leaving template placeholders (`<...>`), sketch dates/authors/naming, stale `docs/ARCHITECTURE.md`, and `docs/upstream/*.md` requests unchecked.
- Proposals using Slice 3's standard file-relative links (`../../src/app.py`) are currently skipped by `referenced_paths()` because of the blanket `".." in token` guard.
- Framework regressions in `agentic/` (broken internal links, unclosed code fences, missing skill entries in `AGENTS.md`, or drifting `review_roles/*.md` heading schemas) had no automated gate in `Justfile` or CI.
- Machine consumers and CI scripts benefit from structured `--format json` output.

## 3. Current Architecture

- `scripts/agentic-lint.py` defines `CHECKS = ("doc-links", "proposals", "validation", "plans", "sketches")` and `Linter` returning `list[Finding]`.
- `scripts/tests/test_agentic_lint.py` tests `Linter` and `main()` using temporary `Repo` fixtures and checks template parity via `TestTemplatesMatchLinter`.
- `Justfile` defines `lint-docs` and `test`; `.github/workflows/ci.yml` runs all four `unittest` suites and `python3 scripts/agentic-lint.py check --root . --strict`.

## 4. Proposed Changes

### Host-project check expansions (`scripts/agentic-lint.py`)
- Expand `CHECKS` to `("doc-links", "proposals", "validation", "plans", "sketches", "architecture", "upstream")`.
- **Placeholder detection:** Detect unfilled angle-bracket placeholders (`<...>`) in header metadata fields of active proposals (including unremoved `Implemented: <ISO 8601...>`), active plans, sketches, and upstream requests, emitting warnings.
- **Sketch checks (`check_sketches`):** Warn if `Author` is missing; error if `Created` or `Updated` is not an ISO 8601 date (`YYYY-MM-DD`); warn if `docs/sketches/<name>.md` is not `snake_case` or exceeds 39 stem characters.
- **Architecture freshness (`check_architecture`):** When `docs/ARCHITECTURE.md` exists, parse `<!-- Generated: YYYY-MM-DD | Base commit: <sha> -->` from its leading lines; warn if missing, if `<sha>` does not exist in Git, or if more than `ARCH_STALE_COMMITS` (20) commits landed since `<sha>` (excluding commits touching only `docs/proposals/`).
- **Upstream requests (`check_upstream`):** For `docs/upstream/*.md`, validate header fields (`Author`, ISO `Date`, `Status` in `{"draft", "sent", "accepted", "rejected", "implemented", "superseded"}`, `Upstream`, `Request class` in `{"defect", "missing-api", "missing-feature", "ergonomics"}`) and required numbered sections from `REQUEST.md`.
- **File-relative links in `referenced_paths()`:** Resolve Markdown links relative to `proposal.parent` when they stay inside `self.root` and outside `docs/proposals`, while continuing to resolve backtick paths from `self.root`.
- **JSON output:** Add `--format text|json` (default `text`) to `check`, emitting `{"findings": [{"path", "line", "level", "check", "message"}], "errors": N, "warnings": M}`.

### Framework self-check mode (`--self`)
- Add `--self` to `check` (and accept `agentic-lint.py --self` via default `check` subcommand). When `--self` is set and `--root` is omitted, default root to `Path(__file__).resolve().parent.parent` (the `agentic/` directory).
- Self-check runs five checks against the framework root:
  1. **Balanced code fences:** Every `.md` file (excluding `.git/`, `project/`) has balanced opening/closing fences (handling backtick/tilde fence length matching).
  2. **Internal relative Markdown links:** Every relative link outside code fences and inline code spans in `.md` files (excluding `.git/`, `project/`, `templates/`, `docs/proposals/done/`) resolves to an existing path.
  3. **Skills registration & frontmatter:** Every `skills/<name>/SKILL.md` starts with YAML-like frontmatter declaring `name: <name>` and non-empty `description:` (stdlib-only parser, no PyYAML), and is referenced in `AGENTS.md`.
  4. **Review supplements & role schema:** Every `lang/<lang>/REVIEW.md` references `../../REVIEW.md`, every `agentic/lang/<lang>/review_roles/<file>.md` it references exists, and every `lang/*/review_roles/*.md` exposes exact `1` `## Role Guideline:` heading and `5` required `###` subsections (`Persona & Mindset`, `*Inspection Checklist*`, `*Anti-Patterns*`, `*Best Practices*`, `*Severity Assessment Criteria*`).
  5. **Template parity:** `templates/{plan,proposal,sketch}.md` sections and `templates/plan.md` header fields match `agentic-lint.py` constants.

### Justfile & CI wiring
- Add `lint-self` recipe to `Justfile` (`python3 scripts/agentic-lint.py check --self --strict`).
- Add a `Self-lint agentic framework` step (`python3 scripts/agentic-lint.py check --self --strict`) to `.github/workflows/ci.yml`.

## 5. Trade-offs

### Benefits
- Catches broken links, unclosed fences, stale architecture maps, incomplete upstream requests, unfilled placeholders, and drifting role schemas automatically in CI.
- Remains 100% Python 3.11+ stdlib only (no PyYAML required for skill frontmatter parsing).
- `--format json` makes linter output directly consumable by automation and agents.

### Costs and Risks
- `ARCH_STALE_COMMITS = 20` is a heuristic; active projects with rapid commits may see warnings before updating `docs/ARCHITECTURE.md`. Mitigation: warning-only severity and `--only` filtering.
- Checking `skills/*/SKILL.md` frontmatter with a stdlib parser must handle YAML folded scalars (`description: >-`) used across all 12 skills. Mitigation: explicitly parse multi-line folded/block scalars and cover with unit tests.

### Alternatives Considered
- **Require PyYAML for frontmatter parsing:** Rejected per `docs/NOTES.md` (zero third-party host dependencies).
- **Separate `self-lint.py` script:** Rejected to keep one single-file linter CLI (`agentic-lint.py`) with shared `Finding`, formatting, and exit-code semantics.

## 6. Implementation Plan

Execute via `agentic/WORKFLOW.md` (Standard change plan in `project/PLAN_linter_expansion_and_self_check.md`, High-Risk Category: `public-api,deployment`).

1. **Task 1: Expand host-project checks and add `--format json` in `scripts/agentic-lint.py`**
   - **Goal:** Add placeholder checks, full sketch validation, `architecture` freshness, `upstream` request checks, file-relative proposal link resolution, and `--format json`.
   - **Files to touch:** `scripts/agentic-lint.py`, `scripts/tests/test_agentic_lint.py`.
   - **Approach:** Extend `CHECKS`, add `check_architecture()`, `check_upstream()`, placeholder helper, enhanced `check_sketches()`, file-relative link resolution in `referenced_paths()`, and `--format` CLI option. Write comprehensive Triad tests for every new check.
   - **Tips and hints:** Keep `iter_prose()` handling variable-length fences cleanly. Ensure existing tests stay green (`SKETCH` fixture has `Author`, `Created`, `Updated`; `docs/ARCHITECTURE.md` in `TestHappyPath` gets a valid `<!-- Generated: ... | Base commit: ... -->` header).
   - **References:** `scripts/agentic-lint.py`, `scripts/tests/test_agentic_lint.py`, `REQUEST.md`, `REARCHITECT.md`, `SKETCH.md`.

2. **Task 2: Add `--self` framework self-check mode to `scripts/agentic-lint.py`**
   - **Goal:** Implement `SelfLinter` / `--self` checks for balanced fences, internal links, skill frontmatter and `AGENTS.md` registration, review supplements and role heading schema, and template parity.
   - **Files to touch:** `scripts/agentic-lint.py`, `scripts/tests/test_agentic_lint.py`.
   - **Approach:** Implement stdlib frontmatter parser supporting `>-` / `|` multiline descriptions, inline-code stripping before link extraction, fence stack matching, and role heading schema checks. Add Triad tests for `--self` on both synthetic fixtures and the live `agentic/` repository.
   - **Tips and hints:** Default `--root` to `Path(__file__).resolve().parent.parent` when `--self` is passed without `--root`.
   - **References:** `scripts/agentic-lint.py`, `REVIEW.md`, `skills/*/SKILL.md`, `templates/*.md`.

3. **Task 3: Wire `lint-self` into `Justfile`, `.github/workflows/ci.yml`, `README.md`, and `docs/NOTES.md`**
   - **Goal:** Expose `lint-self` in `Justfile`, run `--self --strict` in `ci.yml`, and document the new CLI options in `README.md` and `docs/NOTES.md`.
   - **Files to touch:** `Justfile`, `.github/workflows/ci.yml`, `README.md`, `docs/NOTES.md`.
   - **Approach:** Add `lint-self` recipe to `Justfile`, add `Self-lint agentic framework` step to `ci.yml`, document `lint-self` in `README.md` Tools table, and add `--self --strict` to `docs/NOTES.md` Dependency/Final gate commands.
   - **Tips and hints:** Run `just -f Justfile lint-self`, `just -f Justfile test`, and `python3 scripts/agentic-lint.py check --root . --strict` to confirm all pass cleanly.
   - **References:** `Justfile`, `.github/workflows/ci.yml`, `README.md`, `docs/NOTES.md`.

## 7. Implementation Guidance

- **Approach rationale:** Making `agentic-lint.py` verify both consumer repositories and `agentic/` itself turns every invariant from Slices 1–3 into a permanently enforced CI check.
- **Prerequisites:** Understand `agentic-lint.py`'s `Linter`, `Finding`, `iter_prose`, and `Repo` test harness in `test_agentic_lint.py`.
- **Tips and hints:** Use `PYTHONDONTWRITEBYTECODE=1` when running tests; never import third-party packages; test fence matching with 4-backtick fences (used in `PRESENTATION.md` line 121!).
- **Reference material:**
  - `scripts/agentic-lint.py` — existing linter structure.
  - `scripts/tests/test_agentic_lint.py` — existing Triad test suite.
  - `REVIEW.md` — canonical role-file heading schema.

## 8. Testing Strategy

- **Unit tests (`scripts/tests/test_agentic_lint.py`):**
  - Happy path: valid `docs/ARCHITECTURE.md`, valid `docs/upstream/*.md`, file-relative link in proposal tracked for staleness, `--format json` valid JSON payload, `--self` passes cleanly on the live `agentic/` repository.
  - Edge cases: 4-backtick nested fences, inline code links ignored by `--self`, multi-line `description: >-` frontmatter parsing, `docs/ARCHITECTURE.md` with <= 20 commits clean vs > 20 commits warning, `docs/sketches/valid_name.md` clean vs bad name warning.
  - Negative cases: unfilled `<placeholder>` in header warns, bad sketch date errors, stale/missing `ARCHITECTURE.md` header warns, invalid `upstream` status/class/missing section errors, `--self` catches unbalanced fence, broken internal link, unregistered skill, bad skill frontmatter, missing role file, wrong role heading level, and template mismatch.
- **Integration checks:**
  - `just -f Justfile test` (all 4 suites).
  - `just -f Justfile lint-self` (strict self-check on live `agentic/`).
  - `python3 scripts/agentic-lint.py check --root . --strict` and `--format json`.

## 9. Open Questions

None.

## Validation Record

- **Validated:** 2026-12-31 @ `4bf68be` (body `sha256:d4dd99048f0f`)
- **Findings:** 0 critical, 0 warning, 0 note — validated clean (verified `agentic-lint.py`, `test_agentic_lint.py` `TestHappyPath` fixture, `Justfile`, `ci.yml`, `REQUEST.md` sections, and `REVIEW.md` role schema).
