# Architecture Proposal: Python and Go Language Coverage

> **Note:** This proposal follows the workflow defined in [PROPOSAL.md](../../../PROPOSAL.md).

- **Author:** Alexey Sudachan & Antigravity
- **Created:** 2026-12-31
- **Status:** implemented
- **Implemented:** 2026-12-31

## 1. Summary

Close the remaining language-support gaps in `agentic/` by adding `lang/python/PYTHON_ARCHITECT.md`, `lang/go/GO_ARCHITECT.md`, `lang/go/REVIEW.md` (built on the unified `REVIEW.md` core), and four normalized Go review roles under `lang/go/review_roles/`.
Register all new guides across `AGENTS.md`, `README.md`, `REARCHITECT.md`, `REVIEW.md`, and `skills/review/SKILL.md`.

## 2. Motivation

- `lang/python/` currently provides `PYTHON_WORKFLOW.md` and `REVIEW.md` but lacks `PYTHON_ARCHITECT.md`, even though `PROPOSAL.md`, `VALIDATE.md`, and `REARCHITECT.md` direct agents to read `lang/<lang>/<LANG>_ARCHITECT.md`.
- `lang/go/` currently provides only `GO_WORKFLOW.md`, lacking both `GO_ARCHITECT.md` and `REVIEW.md` / `review_roles/`, forcing Go reviews back onto the generic Baseline Change Review Checklist.
- With the unified `REVIEW.md` core and `agentic-lint.py --self` schema enforcement in place from Slices 2 and 4, adding Go review support requires only a slim supplement plus four schema-compliant role files.

## 3. Current Architecture

- `lang/rust/`, `lang/fs/`, and `lang/bash/` provide complete triplets (`<LANG>_WORKFLOW.md`, `<LANG>_ARCHITECT.md`, `REVIEW.md` + `review_roles/`).
- `lang/python/` lacks `PYTHON_ARCHITECT.md`.
- `lang/go/` has only `GO_WORKFLOW.md`.
- `REVIEW.md` lists four supplements (`rust`, `fs`, `python`, `bash`), and `agentic-lint.py --self` automatically checks every `lang/*/REVIEW.md` and `lang/*/review_roles/*.md` file.

## 4. Proposed Changes

### New language guides
- **`lang/python/PYTHON_ARCHITECT.md`:** Covers packaging and module boundaries, typing and serialization contracts, subprocess/shell boundaries, concurrency and resource lifecycles, error models and timeouts, storage/config, native FFI/GIL boundaries, observability, test organization, and analysis tools.
- **`lang/go/GO_ARCHITECT.md`:** Covers module/package visibility (`cmd/`, `internal/`), interfaces and generics, goroutine ownership and `context.Context` propagation, error wrapping, I/O and HTTP/exec timeouts, storage/transactions, CGO/unsafe/build tags, performance and escape analysis, observability, test organization, and Go analysis tools.
- **`lang/go/REVIEW.md`:** Slim supplement referencing `../../REVIEW.md` with Go baseline assumptions (`gofmt`, `go vet`, `golangci-lint`, `go test -race`), CGO/subprocess boundary guidance, Stage 1 role trigger table, example `REVIEW_PLAN.md`, Step 2.1 role map, and Step 2.4 verification commands (`go test -race`, `-benchmem`, `-gcflags=-m`, `govulncheck`).
- **`lang/go/review_roles/*.md`** (all four matching the canonical `## Role Guideline:` + five `###` subsections schema):
  - `concurrency.md` (`Concurrency & Context Expert`)
  - `reliability.md` (`Error & Resource Reliability Expert`)
  - `performance.md` (`Performance & Allocation Expert`)
  - `architecture.md` (`Principal Go Architect`)

### Registration updates
- Update `AGENTS.md`, `README.md`, `REARCHITECT.md`, `REVIEW.md`, and `skills/review/SKILL.md` to list Python and Go architecture guides and Go review roles.

## 5. Trade-offs

### Benefits
- Brings all five supported languages (`rust`, `fs`, `python`, `bash`, `go`) to full parity across Phase 4 workflows, architecture extraction, and multi-pass role-based code review.
- Every new Go role file is automatically enforced by `agentic-lint.py --self` in CI.

### Costs and Risks
- Slightly more documentation to maintain when Go or Python tooling evolves. Mitigation: keep guides focused on durable architectural invariants and link tool overrides to `docs/NOTES.md`.

### Alternatives Considered
- **Leave Go on Baseline Change Review Checklist:** Rejected because Go's dominant production failure modes (goroutine leaks, missing `context.Context` propagation, unclosed `http.Response.Body`, missing HTTP timeouts, mutex copies) benefit directly from dedicated role triggers and checklists.

## 6. Implementation Plan

Execute via `agentic/WORKFLOW.md` (Standard change plan in `project/PLAN_python_and_go_language_coverage.md`, High-Risk Category: `public-api`).

1. **Task 1: Create `lang/python/PYTHON_ARCHITECT.md` and `lang/go/GO_ARCHITECT.md`**
   - **Goal:** Author durable, high-signal architecture analysis guides for Python and Go matching the structure and quality of `RUST_ARCHITECT.md`, `FS_ARCHITECT.md`, and `BASH_ARCHITECT.md`.
   - **Files to touch:** `lang/python/PYTHON_ARCHITECT.md`, `lang/go/GO_ARCHITECT.md`.
   - **Approach:** Cover module boundaries, typing/contracts, concurrency/lifecycles, error boundaries, I/O/FFI, observability, testing, and analysis tools for each ecosystem.
   - **Tips and hints:** Follow `STYLE.md` and ensure balanced code fences.
   - **References:** `lang/rust/RUST_ARCHITECT.md`, `lang/fs/FS_ARCHITECT.md`, `lang/bash/BASH_ARCHITECT.md`.

2. **Task 2: Create `lang/go/REVIEW.md` and four `lang/go/review_roles/*.md` files**
   - **Goal:** Provide a slim Go review supplement built on `REVIEW.md` and four schema-compliant Go review role guidelines.
   - **Files to touch:** `lang/go/REVIEW.md`, `lang/go/review_roles/concurrency.md`, `lang/go/review_roles/reliability.md`, `lang/go/review_roles/performance.md`, `lang/go/review_roles/architecture.md`.
   - **Approach:** Follow the exact `REVIEW.md` supplement layout and canonical role heading schema (`## Role Guideline: ...` + five `###` subsections) with concrete idiomatic Go anti-patterns, best practices, and severity criteria.
   - **Tips and hints:** Run `just -f Justfile lint-self` to verify schema compliance, role path resolution, and balanced fences immediately.
   - **References:** `REVIEW.md`, `lang/python/REVIEW.md`, `lang/python/review_roles/architecture.md`.

3. **Task 3: Register new guides in `AGENTS.md`, `README.md`, `REARCHITECT.md`, `REVIEW.md`, and `skills/review/SKILL.md`**
   - **Goal:** Expose Python and Go architecture guides and Go review workflow in all entry points and index tables.
   - **Files to touch:** `AGENTS.md`, `README.md`, `REARCHITECT.md`, `REVIEW.md`, `skills/review/SKILL.md`.
   - **Approach:** Add Go to the code review routing rows, add `PYTHON_ARCHITECT.md` and `GO_ARCHITECT.md` to `REARCHITECT.md` Section 5 and `README.md` Language Support table, and add Go to `REVIEW.md` and `skills/review/SKILL.md`.
   - **Tips and hints:** Confirm `just -f Justfile lint-self` and `just -f Justfile test` pass with zero warnings.
   - **References:** `AGENTS.md:28`, `README.md:31-38`, `REARCHITECT.md:54-60`, `REVIEW.md:172-180`, `skills/review/SKILL.md`.

## 7. Implementation Guidance

- **Approach rationale:** Completing Python and Go brings all five framework languages to uniform quality across Sketch → Proposal → Validation → Implementation → Review → Architecture Extraction.
- **Prerequisites:** Familiarity with `REVIEW.md`, `lang/rust/RUST_ARCHITECT.md`, and `agentic-lint.py --self` role schema rules.
- **Tips and hints:** Every Go code example inside `lang/go/review_roles/*.md` must use balanced `go` code fences and idiomatic Go 1.21+ standard library APIs.
- **Reference material:**
  - `REVIEW.md` — canonical supplement and role schema.
  - `lang/python/review_roles/*.md` — reference role style and density.

## 8. Testing Strategy

- **Automated self-check & tests:**
  - `just -f Justfile lint-self` verifies `lang/go/REVIEW.md` links `../../REVIEW.md`, all 4 Go role files exist and match the exact `## Role Guideline:` + five `###` heading schema, all internal links resolve across updated docs, and all code fences are balanced.
  - `just -f Justfile test` verifies all 98 unit tests (including live `TestSelfLinter.test_live_agentic_repo_passes_self_check`) pass.
  - `python3 scripts/agentic-lint.py check --root . --strict` exits 0.

## 9. Open Questions

None.

## Validation Record

- **Validated:** 2026-12-31 @ `cdeead7` (body `sha256:a0aec83d8f2c`)
- **Findings:** 0 critical, 0 warning, 0 note — validated clean (verified `REVIEW.md` supplement layout, `agentic-lint.py --self` role schema, and all registration targets).
