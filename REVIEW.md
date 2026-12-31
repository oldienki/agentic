# REVIEW.md — Multi-Pass Role-Based Code Review Workflow

This document defines the canonical three-stage code review workflow used across all languages in `agentic/`.
Pair this file with the language-specific supplement `agentic/lang/<lang>/REVIEW.md` for each modified language.
For languages without a supplement, apply the Baseline Change Review Checklist in [WORKFLOW.md](WORKFLOW.md) Phase 5.2.

> **Note:** All review documents produced under this workflow follow [STYLE.md](STYLE.md).

---

## Core Principles

Never run a code review as a single broad pass. Execute three sequential stages:

1. **Plan Generation** (`REVIEW_PLAN.md`).
2. **Role-Based Incremental Execution** (`INTERMEDIATE_REVIEW.md`).
3. **Final Synthesis** (`FINAL_REVIEW.md`).

### Review Artifact Location

Write all three files to `project/reviews/<review_name>/`:
- Under [WORKFLOW.md](WORKFLOW.md) Phase 5, `<review_name>` is the plan name (for example, `project/reviews/analytics_integration/`).
- For a standalone review, `<review_name>` is `<branch>_<short_hash>`.

Git does not track `project/`. Never commit review files.

### Baseline Assumptions

- The target code already passes the project's formatter, linter, and type/syntax checker defined in `docs/NOTES.md`, `docs/TESTING_NOTES.md`, or `lang/<lang>/<LANG>_WORKFLOW.md`.
- Do not report basic syntax issues, formatting, import order, or micro-style lints already enforced by project tools.
- Act as a Principal Engineer focused on correctness, safety, concurrency, resource lifecycle, trust boundaries, and architecture.

### Multi-Language Diffs

When a diff spans multiple languages with supplements in `lang/<lang>/REVIEW.md`:
1. Create one combined `REVIEW_PLAN.md`.
2. Route each file by its own language's trigger table.
3. Review files in a language without a supplement using the Baseline Change Review Checklist in [WORKFLOW.md](WORKFLOW.md) Phase 5.2.
4. When one language invokes, generates, or parses the output of another (for example, Python invoking a shell script or Rust FFI), add a cross-boundary task checking argument passing, exit-code handling, and output parsing on both sides.

---

## STAGE 1: Review Plan Generation (`REVIEW_PLAN.md`)

1. Inspect the provided `git diff` or commit range (`<base_commit>..HEAD`).
2. Read `docs/NOTES.md` (if present) and the `lang/<lang>/REVIEW.md` supplement for every modified language.
3. Perform any language-specific pre-routing step (for example, recording shell dialects in [lang/bash/REVIEW.md](lang/bash/REVIEW.md)).
4. Create `REVIEW_PLAN.md` in `project/reviews/<review_name>/`.
5. Split the diff into targeted, domain-specific tasks and assign a role to each task using the language supplement's trigger table.
6. Format every task with an uncompleted checkbox `[ ]`:
   ```markdown
   # Review Plan

   - [ ] **[Role: <Role Name>]** <Targeted inspection goal> in `path/to/file`
   ```

### Multi-Role Task Handling

If one diff hunk triggers multiple roles, create a **separate task** for each role on the same code region.
Each role examines the region independently through its own lens to prevent premature convergence.

### Large Diff Batching

If the diff exceeds **20 files**, group related files into tasks per module, directory, or functional area instead of one task per file.

---

## STAGE 2: Incremental Role Execution (`INTERMEDIATE_REVIEW.md`)

Execute tasks from `REVIEW_PLAN.md` one by one. Do not analyze multiple tasks simultaneously.

> **Parallel mode (optional):** With the user's approval, run Stage 2 with one sub-agent per role per [REVIEW_AGENTS.md](REVIEW_AGENTS.md). Stages 1 and 3 stay identical.

For each task:

### Step 2.1: Load Just-In-Time (JIT) Role Context

Before inspecting code, read:
1. The assigned role's guideline file (`agentic/lang/<lang>/review_roles/<role>.md`).
2. `docs/NOTES.md` (if present) and `agentic/lang/<lang>/notes/` (if present) for project and language constraints the role must enforce.

Adopt the persona, checklist, anti-patterns, best practices, and severity criteria in the role file.

### Step 2.2: Inspect Code & Append Findings

Inspect the code exclusively through the loaded role.
Append findings to `INTERMEDIATE_REVIEW.md` using this template:

```markdown
### [Role Name] Task Title

#### 🚨 Issues Found
- **[Severity: CRITICAL | WARNING | NITPICK]** `path/to/file:line_number`
  - **Summary:** Concise description of the problem.
  - **Risk:** Concrete technical consequence.
  - **Suggested Fix:** Concrete idiomatic code or refactoring pattern.

#### ✨ Good Practices
- Highlight robust safety invariants, clean boundaries, or well-tested failure paths.
```

### Step 2.3: Update Plan

Mark the completed task `[x]` in `REVIEW_PLAN.md`.

### Step 2.4: Optional Verification

When cheap and safe, confirm or refute a suspected defect using the targeted checks listed in `lang/<lang>/REVIEW.md` Step 2.4.
Record verification outcomes in the task's `INTERMEDIATE_REVIEW.md` entry.
Never run verification against real hardware, production services, external systems, or the user's real environment without explicit user approval.

---

## STAGE 3: Final Synthesis (`FINAL_REVIEW.md`)

Once every task in `REVIEW_PLAN.md` is `[x]`:

1. Read the entire `INTERMEDIATE_REVIEW.md`.
2. Deduplicate overlapping findings discovered across different roles.
3. Apply the **Severity Escalation Rules** (below plus any language-specific escalation rule in `lang/<lang>/REVIEW.md`).
4. Write `FINAL_REVIEW.md` using the template below.

### Severity Escalation Rules

- If **two or more roles** independently flag `WARNING` findings on the **same code region**, escalate to `CRITICAL`.
- If a `WARNING` from one role **enables or worsens** a `CRITICAL` finding from another role, escalate the `WARNING` to `CRITICAL`.
- Apply any additional language-specific escalation rules from `lang/<lang>/REVIEW.md`.
- Document the escalation rationale in `FINAL_REVIEW.md`.

### Review Metadata Header

Both `INTERMEDIATE_REVIEW.md` and `FINAL_REVIEW.md` must begin with this header:

```markdown
<!-- Review Metadata -->
<!-- Date: YYYY-MM-DDTHH:MM:SSZ -->
<!-- Commit: <git_commit_hash> -->
<!-- Branch: <git_branch> -->
<!-- Range: <base_commit>..<head_commit> -->
<!-- Files Changed: <count> -->
<!-- Roles Invoked: <comma-separated list> -->
```

### `FINAL_REVIEW.md` Template

```markdown
# Final Code Review Report

<!-- Review Metadata (as above) -->

## Executive Summary
- **Overall Verdict:** `APPROVE` | `NEEDS_CHANGES` | `BLOCK`
- Summary of code quality and key risks in 2–3 sentences.

## 🚨 Blockers & Critical Issues (Must Fix)

## ⚠️ Important Recommendations

## ✨ Highlights & Good Practices

## 🔍 Nitpicks & Minor Notes (Optional)
```

5. Summarize the verdict and top findings in chat and point the user to `FINAL_REVIEW.md`.
6. Keep `REVIEW_PLAN.md` and `INTERMEDIATE_REVIEW.md` as a local audit trail.

Under [WORKFLOW.md](WORKFLOW.md) Phase 5, copy the verdict and findings list into the plan's **Change Review** section and enter Phase 5.3 if `CRITICAL` or actionable `WARNING` findings remain.

---

## Language Supplements & Adding a Role

Available language supplements:
- Rust: [lang/rust/REVIEW.md](lang/rust/REVIEW.md)
- F#: [lang/fs/REVIEW.md](lang/fs/REVIEW.md)
- Python: [lang/python/REVIEW.md](lang/python/REVIEW.md)
- Go: [lang/go/REVIEW.md](lang/go/REVIEW.md)
- Bash / POSIX `sh`: [lang/bash/REVIEW.md](lang/bash/REVIEW.md)

To add a review role to a language:
1. Create `agentic/lang/<lang>/review_roles/<role_slug>.md` with this exact heading hierarchy:
   - `## Role Guideline: <Role Name>`
   - `### Persona & Mindset`
   - `### <Domain> Inspection Checklist`
   - `### ❌ Anti-Patterns to Flag`
   - `### ✅ Best Practices to Recommend`
   - `### Severity Assessment Criteria for <Domain>`
2. Add a row to the language supplement's Stage 1 trigger table and a line to its Step 2.1 role map.
