# Architecture Proposal: Unified Review Architecture and Role Consistency

> **Note:** This proposal follows the workflow defined in [PROPOSAL.md](../../PROPOSAL.md).

- **Author:** Alexey Sudachan & Antigravity
- **Created:** 2026-12-31
- **Status:** implemented
- **Implemented:** 2026-12-31

## 1. Summary

Extract the duplicated three-stage code review procedure, report templates, metadata headers, severity escalation rules, and Phase 5 integration out of the four language `REVIEW.md` files into one canonical `REVIEW.md` at the repository root.
Refactor `lang/rust/REVIEW.md`, `lang/fs/REVIEW.md`, `lang/python/REVIEW.md`, and `lang/bash/REVIEW.md` into concise language supplements and normalize section heading levels across all 17 `lang/*/review_roles/*.md` files.

## 2. Motivation

Each language `REVIEW.md` currently repeats ~120 lines of identical scaffolding, which caused measurable drift:

- `lang/rust/REVIEW.md` and `lang/fs/REVIEW.md` omit `<!-- Range: <base_commit>..<head_commit> -->` in the Review Metadata Header, omit reading `docs/NOTES.md` in Step 2.1, omit the `Multi-Language Diffs` section, and omit the Phase 5 instruction to copy the verdict and findings into the plan's Change Review section.
- Five of the 17 role files (`lang/fs/review_roles/architecture.md`, `lang/fs/review_roles/concurrency.md`, `lang/rust/review_roles/architecture.md`, `lang/rust/review_roles/concurrency.md`, and `lang/rust/review_roles/unsafe_expert.md`) use `##` instead of `###` for one or more required subsections, breaking structural uniformity across role files.
- Adding future languages (such as Go in Slice 6) would otherwise copy-paste another ~170 lines of shared workflow rules.

## 3. Current Architecture

- Four standalone files (`lang/rust/REVIEW.md`, `lang/fs/REVIEW.md`, `lang/python/REVIEW.md`, `lang/bash/REVIEW.md`) each define Stages 1–3, templates, metadata headers, and escalation rules independently.
- `REVIEW_AGENTS.md` defines optional parallel Stage 2 execution referencing `lang/<lang>/REVIEW.md`.
- `AGENTS.md`, `PROCESS.md`, `WORKFLOW.md`, `README.md`, and `skills/review/SKILL.md` point directly to `lang/<lang>/REVIEW.md`.
- 17 role files live under `lang/{rust,fs,python,bash}/review_roles/*.md`.

## 4. Proposed Changes

### Structural changes
- Create canonical `REVIEW.md` at the `agentic/` root defining:
  - Three-stage review lifecycle (`REVIEW_PLAN.md`, `INTERMEDIATE_REVIEW.md`, `FINAL_REVIEW.md`) and artifact path (`project/reviews/<review_name>/`).
  - Multi-language diff routing and boundary-task rules.
  - Stage 1 deconstruction, multi-role task handling, and >20-file batching rules.
  - Stage 2 sequential execution, optional parallel mode link (`REVIEW_AGENTS.md`), JIT role loading + `docs/NOTES.md` reading, Step 2.2 findings template, Step 2.3 plan update, and Step 2.4 safety guardrails.
  - Stage 3 synthesis, deduplication, base Severity Escalation Rules, Review Metadata Header (including `Range`), `FINAL_REVIEW.md` template, audit-trail policy, and `WORKFLOW.md` Phase 5 handoff.
  - Canonical role-file schema (`## Role Guideline: <Name>` followed by five `###` subsections: `Persona & Mindset`, `<Domain> Inspection Checklist`, `❌ Anti-Patterns to Flag`, `✅ Best Practices to Recommend`, `Severity Assessment Criteria for <Domain>`).
- Refactor `lang/rust/REVIEW.md`, `lang/fs/REVIEW.md`, `lang/python/REVIEW.md`, and `lang/bash/REVIEW.md` into slim language supplements referencing `../../REVIEW.md` and containing only language-specific baseline assumptions, pre-routing/boundary rules (including Bash dialect table), Stage 1 trigger table and example plan, Step 2.1 role file map, Step 2.4 verification commands, and language-specific escalation overrides.
- Normalize the 5 non-conforming `review_roles/*.md` files so all 17 role files share identical `##` / `###` heading hierarchy.
- Update `AGENTS.md`, `README.md`, `PROCESS.md`, `WORKFLOW.md`, `REVIEW_AGENTS.md`, and `skills/review/SKILL.md` to reference `REVIEW.md` alongside `lang/<lang>/REVIEW.md`.

```mermaid
flowchart TD
    Core[REVIEW.md Core 3-Stage Protocol] --> Parallel[REVIEW_AGENTS.md Parallel Mode]
    Core --> Rust[lang/rust/REVIEW.md Supplement]
    Core --> Fs[lang/fs/REVIEW.md Supplement]
    Core --> Py[lang/python/REVIEW.md Supplement]
    Core --> Bash[lang/bash/REVIEW.md Supplement]
    Rust --> RustRoles[lang/rust/review_roles/*.md]
    Fs --> FsRoles[lang/fs/review_roles/*.md]
    Py --> PyRoles[lang/python/review_roles/*.md]
    Bash --> BashRoles[lang/bash/review_roles/*.md]
```

## 5. Trade-offs

### Benefits
- Single source of truth eliminates cross-language drift permanently.
- Rust and F# reviews immediately gain `Range` metadata, `docs/NOTES.md` enforcement, multi-language diff routing, and Phase 5 plan handoff.
- Adding Go (or any future language) requires only a concise ~60-line supplement plus role files.
- Uniform `review_roles/*.md` heading schema enables automated validation in `agentic-lint.py --self` (Slice 4).

### Costs and Risks
- Agents running a language review read two files (`REVIEW.md` + `lang/<lang>/REVIEW.md`) instead of one, though combined length is smaller than the previous duplicated docs and shared rules stay cached across multi-language diffs.
- `REVIEW_AGENTS.md` role-agent brief must point role agents to both `REVIEW.md` (Step 2.2 template and Stage 2 rules) and `lang/<lang>/REVIEW.md` (Step 2.4 checks).

### Alternatives Considered
- **Keep duplicated `lang/<lang>/REVIEW.md` files and enforce parity via tests:** Rejected because editing four files for every process tweak creates unnecessary maintenance churn and bloats multi-language reviews.

## 6. Implementation Plan

Execute via `agentic/WORKFLOW.md` (Standard change plan in `project/PLAN_unified_review_architecture.md`, High-Risk Category: `public-api`).

1. **Task 1: Create canonical `REVIEW.md` and update router/workflow references**
   - **Goal:** Author `REVIEW.md` with the complete shared 3-stage workflow, templates, metadata, escalation, Phase 5 handoff, and role schema; update `AGENTS.md`, `README.md`, `PROCESS.md`, `WORKFLOW.md`, `REVIEW_AGENTS.md`, and `skills/review/SKILL.md`.
   - **Files to touch:** `REVIEW.md`, `AGENTS.md`, `README.md`, `PROCESS.md`, `WORKFLOW.md`, `REVIEW_AGENTS.md`, `skills/review/SKILL.md`.
   - **Approach:** Consolidate the latest shared sections from `lang/python/REVIEW.md` and `lang/bash/REVIEW.md` into `REVIEW.md` following `STYLE.md`. Update `REVIEW_AGENTS.md` brief to reference `REVIEW.md` alongside `lang/<lang>/REVIEW.md`. Update router/README/WORKFLOW/PROCESS/skill links.
   - **Tips and hints:** Keep `REVIEW.md` concise and strictly aligned with `WORKFLOW.md` Phase 5 and `REVIEW_AGENTS.md`.
   - **References:** `lang/python/REVIEW.md`, `lang/bash/REVIEW.md`, `REVIEW_AGENTS.md`, `WORKFLOW.md:313-355`.

2. **Task 2: Refactor all four `lang/<lang>/REVIEW.md` files into slim supplements**
   - **Goal:** Slim `lang/rust/REVIEW.md`, `lang/fs/REVIEW.md`, `lang/python/REVIEW.md`, and `lang/bash/REVIEW.md` to reference `../../REVIEW.md` and preserve every language-specific trigger, role mapping, baseline assumption, verification hint, and escalation override.
   - **Files to touch:** `lang/rust/REVIEW.md`, `lang/fs/REVIEW.md`, `lang/python/REVIEW.md`, `lang/bash/REVIEW.md`.
   - **Approach:** Remove duplicated Stage 1–3 boilerplate, report templates, and base escalation rules while preserving all domain-specific content verbatim or tightened per `STYLE.md`. Ensure Rust and F# explicitly note multi-language boundaries and `docs/NOTES.md` via `../../REVIEW.md`.
   - **Tips and hints:** Verify every role file path referenced in each supplement exists on disk and all code fences are balanced.
   - **References:** `REVIEW.md`, `lang/rust/REVIEW.md`, `lang/fs/REVIEW.md`, `lang/python/REVIEW.md`, `lang/bash/REVIEW.md`.

3. **Task 3: Normalize heading hierarchy across all `lang/*/review_roles/*.md` files**
   - **Goal:** Standardize the 5 non-conforming role files to `## Role Guideline: ...` + five `###` subsections so all 17 role files share one exact schema.
   - **Files to touch:** `lang/fs/review_roles/architecture.md`, `lang/fs/review_roles/concurrency.md`, `lang/rust/review_roles/architecture.md`, `lang/rust/review_roles/concurrency.md`, `lang/rust/review_roles/unsafe_expert.md`.
   - **Approach:** Change subsection headings from `## ` to `### ` in those five files without changing any technical content. Verify all 17 files programmatically.
   - **Tips and hints:** Do not alter `## Role Guideline: ...` at the top of each file; only normalize the 5 child sections.
   - **References:** `REVIEW.md`, `lang/python/review_roles/architecture.md`.

## 7. Implementation Guidance

- **Approach rationale:** Extracting shared review mechanics before Slice 3 (workflow ergonomics) and Slice 6 (Go review) prevents multiplying duplicated prose and guarantees uniform review output across every supported language.
- **Prerequisites:** Familiarity with all four `lang/<lang>/REVIEW.md` files, `REVIEW_AGENTS.md`, and `WORKFLOW.md` Phase 5.
- **Tips and hints:** Verify with a Python check that every role path in `lang/*/REVIEW.md` exists, every code fence is balanced, and all 17 `review_roles/*.md` files expose exact `## Role Guideline:` + five `###` headings.
- **Reference material:**
  - `lang/python/REVIEW.md` & `lang/bash/REVIEW.md` — most up-to-date review conventions.
  - `REVIEW_AGENTS.md` — parallel role-agent mode contract.
  - `WORKFLOW.md` — Phase 5 Change Review integration.

## 8. Testing Strategy

- **Structural verification checks:**
  - Verify every `lang/*/REVIEW.md` links to `../../REVIEW.md`, has balanced code fences, and every referenced `review_roles/*.md` file exists.
  - Verify all 17 `lang/*/review_roles/*.md` files match the exact heading schema (`1` top `## Role Guideline:` heading + `5` required `###` subsections).
  - Verify `just -f Justfile test` passes all four unit test suites.
  - Verify `python3 scripts/agentic-lint.py check --root . --strict` exits 0.
- **Invariant checks:**
  - No broken relative links across `REVIEW.md`, `REVIEW_AGENTS.md`, `lang/*/REVIEW.md`, `AGENTS.md`, `README.md`, `PROCESS.md`, `WORKFLOW.md`, and `skills/review/SKILL.md`.

## 9. Open Questions

None.

## Validation Record

- **Validated:** 2026-12-31 @ `3c6738e` (body `sha256:8289a3a6f338`)
- **Findings:** 0 critical, 0 warning, 0 note — validated clean (verified all 17 role files, all `REVIEW.md` references across `agentic/`, and section alignment).
