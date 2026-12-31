# Design Sketch: Agentic Framework Hardening, Deduplication, and Expansion

> **Note:** This sketch follows the workflow defined in [SKETCH.md](../SKETCH.md).

- **Author:** Alexey Sudachan & Antigravity
- **Created:** 2026-12-31
- **Updated:** 2026-12-31
- **Status:** realized

## 1. Vision and Goals

Evolve `agentic/` into a self-verifying, internally consistent, and context-efficient engineering framework for AI coding agents.
Eliminate drift across workflow documents, templates, language guides, skills, and host tooling while expanding automated self-checks and closing remaining gaps in Python and Go support.

1. **Zero internal drift:** Keep workflows, templates, skills, language guides, and scripts aligned through single-source ownership and automated self-checks.
2. **Continuous self-verification:** Run unit tests and framework self-lint checks in GitHub Actions on every push and pull request.
3. **Lower context overhead:** Make skills thin entry points and remove duplicated review scaffolding so agents spend context on code instead of repeated prose.
4. **Reliable host tooling:** Harden Docker-backed CLI tools with host user mapping, subprocess timeouts, safe MCP config updates, and portable `Justfile` recipes.
5. **Complete Python and Go coverage:** Bring Python and Go up to parity with Rust, F#, and Bash across architecture and review guides.
6. **Fast project onboarding:** Provide an idempotent bootstrap flow and clean skill-link lifecycle management for host repositories.

## 2. Core Principles and Constraints

- **Python stdlib only:** Every script under `scripts/` and `tools/` must run on Python 3.11+ using only the standard library.
- **Single source of truth:** Each rule lives in one canonical file. Skills and language supplements reference the canonical file instead of copying its checklist.
- **Standard Markdown portability:** Relative links resolve from the containing file so links work in GitHub, CLion, VS Code, and local Markdown tools.
- **Self-hosting dogfooding:** `agentic/` follows its own process (`SKETCH.md`, `PROPOSAL.md`, `VALIDATE.md`, `WORKFLOW.md`, `docs/NOTES.md`) on its `master` branch.
- **Backwards-compatible host adoption:** Existing consumer repositories keep working cleanly; breaking metadata changes (such as plan `Tier`) degrade gracefully or warn clearly during migration.
- **English documentation:** All framework documents, templates, scripts, and comments stay in English.

## 3. High-Level Architecture

The target framework separates shared process rules, language-specific modules, thin client adapters, and self-checking automation into clear layers:

```text
agentic/
├── AGENTS.md                  # Generic master router
├── PROCESS.md / SKETCH.md / PROPOSAL.md / VALIDATE.md / WORKFLOW.md
├── REVIEW.md                  # Unified 3-stage review core (new)
├── REVIEW_AGENTS.md           # Parallel role-agent execution mode
├── STYLE.md                   # Hard rules vs. style guidelines
├── templates/                 # Plan, proposal, and sketch skeletons (file-relative links)
├── lang/<lang>/               # <LANG>_WORKFLOW.md, <LANG>_ARCHITECT.md, slim REVIEW.md, review_roles/, notes/
├── skills/<name>/SKILL.md     # Thin client entrypoints (including revision and request)
├── scripts/                   # agentic-lint.py (+ --self), link-skills.py (+ --prune), bootstrap.py
├── tools/                     # Hardened Docker CLIs (ghidra, presentation, deepdive)
├── docs/                      # Framework's own SKETCH.md, NOTES.md, and proposals
└── .github/workflows/         # ci.yml (unit tests + self-lint) + Docker image publishers
```

```mermaid
flowchart TD
    Router[AGENTS.md Router] --> Core[Core Workflows & REVIEW.md]
    Skills[Thin skills/*/SKILL.md] --> Core
    Core --> Lang[lang/ Supplements & Roles]
    Core --> Templates[templates/ Skeletons]
    Scripts[scripts/ Lint, Link, Bootstrap] --> Core
    Scripts --> Templates
    Scripts --> Lang
    Tools[tools/ Ghidra, Presentation, DeepDive] --> Docker[Docker Engines]
    CI[.github/workflows/ci.yml] --> Scripts
    CI --> Tests[Unit Test Suites]
```

## 4. Key Design Decisions and Trade-offs

- **File-relative Markdown links everywhere:** Adopt standard file-relative links across templates, workflows, and generated docs, matching `ARTICLE.md` and `GHIDRA.md`.
  - *Trade-off:* Moving an active proposal to `docs/proposals/done/` changes relative depth by one directory. `agentic-lint.py` catches broken relative links on archive.
- **Shared `agentic/REVIEW.md` core with slim language supplements:** Move the 3-stage flow, artifact paths, report templates, metadata headers, escalation rules, and Phase 5 integration into `agentic/REVIEW.md`. Keep only language baseline checks, role trigger tables, verification hints, and dialect rules inside `lang/<lang>/REVIEW.md`.
  - *Trade-off:* Agents open two short files instead of one long file, but total line count drops and cross-language drift disappears.
- **Canonical Ghidra export directory (`docs/re-exports/`):** Standardize documentation (`AGENTS.md`, `REARCHITECT.md`, `GHIDRA.md`, `skills/ghidra/SKILL.md`) on `docs/re-exports/` to match `ghidra-mcp.py` and keep generated reverse-engineering artifacts under `docs/`.
  - *Trade-off:* Projects with an existing root `re-exports/` folder override `exports_dir` in `.ghidra.json` or move the directory.
- **Thin `SKILL.md` wrappers:** Limit each `SKILL.md` to discovery metadata, trigger intent, and a pointer to the owning workflow file, eliminating duplicated multi-phase checklists.
  - *Trade-off:* Clients that only preload `SKILL.md` rely on reading the referenced workflow file before acting, which `AGENTS.md` already enforces.
- **Explicit post-validation commit step:** Close `VALIDATE.md` by prompting or committing amended proposals with their `Validation Record` before Phase 0 starts.
  - *Trade-off:* Adds one small commit per validation pass, but prevents dirty-worktree friction and stale `<short_hash>` markers at Phase 0.
- **Pragmatic `WORKFLOW.md` and `STYLE.md` guardrails:** Allow test-alongside implementation when test-first causes churn on exploratory APIs, refactors, or FFI/hardware boundaries (keeping Triad coverage mandatory before Phase 4). Scope the 2-attempt circuit breaker to repeated failures of the same root cause. Define `Base Commit` handling after rebase or merge. Split `STYLE.md` into machine-checked Hard Rules and human-judged Style Guidelines.
  - *Trade-off:* Slightly more nuance in rules, but fewer false `blocked` stops and less friction during real implementation.
- **Full Python and Go parity in scope:** Add `PYTHON_ARCHITECT.md`, `GO_ARCHITECT.md`, and `lang/go/REVIEW.md` with Go review roles, plus `revision` and `request` skills.
  - *Trade-off:* Larger total roadmap (six slices instead of five), isolated in a dedicated final slice so core hardening ships first.

## 5. Phased Roadmap

Each slice becomes one concrete proposal under `agentic/PROPOSAL.md`, validated via `agentic/VALIDATE.md` before implementation.

1. **Correctness, CI, and Repository Hygiene** *(implemented: `a7a92eb`, `07de575`, `f36482d`, `5640a9c`)*:
   - Fix `agentic-lint.py` bugs (`file:line` path extraction in validation freshness; explicit `Tier` detection for Minor vs. Standard plans).
   - Align Ghidra documentation on `docs/re-exports/` and the actual MCP tool name `list_project_binaries`.
   - Fix unclosed code fences in `lang/rust/REVIEW.md` and `lang/fs/REVIEW.md`, and fix the unquoted image link in `PRESENTATION.md`.
   - Add `agentic/.gitignore`, `agentic/docs/NOTES.md`, fix `ghidra-mcp.yml` branch triggers for `master`, and add `.github/workflows/ci.yml` running all unit tests.
2. **Unified Review Architecture and Role Consistency** *(implemented: `74b389e`, `2ecaa19`, `645f3b4`)*:
   - Extract the common 3-stage review workflow, metadata headers, report templates, escalation rules, and Phase 5 integration into `agentic/REVIEW.md`.
   - Refactor `lang/rust/REVIEW.md`, `lang/fs/REVIEW.md`, `lang/python/REVIEW.md`, and `lang/bash/REVIEW.md` into slim language supplements with full parity (including `Range`, `docs/NOTES.md`, and multi-language routing).
   - Normalize section headings across all `lang/*/review_roles/*.md` files to match one documented schema.
3. **Workflow Ergonomics, Links, Skills, and Style Rules** *(implemented: `7087fdf`, `407f0a1`, `31c6209`)*:
   - Standardize file-relative Markdown links across `templates/*.md`, `WORKFLOW.md`, `PROPOSAL.md`, `SKETCH.md`, and `ARTICLE.md`.
   - Define the post-validation commit handoff in `VALIDATE.md` and align `skills/validate/SKILL.md`.
   - Slim all `skills/*/SKILL.md` files into thin entrypoints and add missing `revision` and `request` skills.
   - Refine `WORKFLOW.md` (test-first exceptions, per-root-cause circuit breaker, `Base Commit` rebase/merge guidance, worktree clarification) and split `STYLE.md` into Hard Rules and Style Guidelines.
4. **Linter Expansion and Framework Self-Check** *(implemented: `955742e`, `d0b91b4`, `93f9871`)*:
   - Extend `agentic-lint.py` with template placeholder detection, sketch date/author/naming checks, `docs/ARCHITECTURE.md` freshness checks, `docs/upstream/*.md` checks, and `--format json` output.
   - Add an `agentic-lint.py --self` mode verifying internal links, balanced code fences, skill/workflow registration, and `review_roles` schema compliance across `agentic/`.
   - Wire `agentic-lint.py --self` into `Justfile` and `.github/workflows/ci.yml`.
5. **Tooling Hardening and Project Bootstrap** *(implemented: `667f278`, `a456aab`, `69d3142`)*:
   - Pass host `--user uid:gid` in `ghidra-mcp.py` Docker invocations and guard against silent global MCP config overwrites in `connect`.
   - Add configurable subprocess timeouts to Docker runs in `presentation.py` and `deepdive.py`.
   - Remove the undocumented `git-docker-publish` dependency and hardcoded DeepDive image tags from `Justfile`.
   - Add `--prune` stale-symlink cleanup to `link-skills.py` and introduce an idempotent `bootstrap` script/recipe for onboarding new host repositories.
6. **Python and Go Language Coverage** *(implemented: `e6b3c17`, `d6ac7b0`, `5398780`)*:
   - Add `agentic/lang/python/PYTHON_ARCHITECT.md` covering package structure, typing boundaries, subprocess/async safety, and packaging layouts.
   - Add `agentic/lang/go/GO_ARCHITECT.md`, `agentic/lang/go/REVIEW.md`, and `agentic/lang/go/review_roles/` built on the unified `agentic/REVIEW.md` core.
   - Update `AGENTS.md`, `README.md`, `REARCHITECT.md`, and `skills/review/SKILL.md` to register the new guides.

## 6. Out of Scope and Non-Goals

- **New programming languages beyond existing five:** C, C++, TypeScript, and JavaScript guides stay out of scope for this sketch.
- **New presentation or TTS rendering engines:** Adding Slidev, Typst, or new ONNX TTS engines belongs to separate tool proposals.
- **Third-party Python dependencies:** Converting `scripts/` or `tools/` to a packaged Python project with external PyPI dependencies is explicitly rejected.
- **Client-specific proprietary lock-in:** Keep `AGENTS.md` and workflows agent-agnostic; client adapters stay isolated in `scripts/` and `skills/`.
- **Automated prose rewriting:** `agentic-lint.py` enforces structural and link invariants, not NLP-based voice or sentence-length rewriting.

## 7. Open Questions and Future Ideas

- **Additional agent clients in `link-skills.py`:** Evaluate first-class support for Cursor, Windsurf (`.windsurfrules`, `.windsurf/workflows/`), or Codex CLI if adopted in future projects.
- **Host-level `git` hook integration:** Consider an optional pre-commit snippet running `agentic-lint.py check` for repositories that track `docs/proposals/` and `docs/SKETCH.md`.
- **Plan migration helper:** Decide whether `agentic-lint.py` should warn or error on legacy `project/PLAN_*.md` files that predate the explicit `Tier` metadata field.
- **C/C++ embedded specialization:** Future candidate language module (`lang/c/`) for OpenWrt/bare-metal C targets once Python and Go reach parity.
