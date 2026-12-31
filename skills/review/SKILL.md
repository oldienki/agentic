---
name: review
description: >-
  Run a multi-pass, role-based code review of a diff, branch, commit range, or set of files using
  the language review workflows in agentic/lang/<lang>/REVIEW.md (Rust, F#, Python, Bash/POSIX sh),
  or the Baseline Change Review Checklist for other languages. Produces REVIEW_PLAN.md,
  INTERMEDIATE_REVIEW.md, and FINAL_REVIEW.md with a verdict. Use when the user asks to review
  code, audit a PR, inspect a diff, or when WORKFLOW.md Phase 5 reviews a plan's changes.
---

# Role-Based Code Review Skill

Follow the canonical review workflow in [REVIEW.md](../../REVIEW.md) paired with the language supplement for each language in the diff: [Rust](../../lang/rust/REVIEW.md), [F#](../../lang/fs/REVIEW.md), [Python](../../lang/python/REVIEW.md), [Bash/POSIX sh](../../lang/bash/REVIEW.md). For languages without a supplement, use the Baseline Change Review Checklist in [WORKFLOW.md](../../WORKFLOW.md) Phase 5.2.

## Quick Execution Checklist

1. Fix the review scope: the range the user named, or `<base_commit>..HEAD` of the active plan under WORKFLOW.md Phase 5 (excluding out-of-plan Trivial commits). Run `git diff --stat` on it and list the languages it touches.
2. Read `docs/NOTES.md` (if present) and the `REVIEW.md` of every language in the diff before inspecting code.
3. Write all review files to `project/reviews/<review_name>/`: the plan name under Phase 5, otherwise `<branch>_<short_hash>`. Never commit them.
4. Follow the three stages strictly:
   - **Stage 1:** Create one `REVIEW_PLAN.md`. Route each file by its own language's trigger table, create one task per role per code region, and add a boundary task when one language invokes or generates another. For Bash, record each script's dialect first.
   - **Stage 2:** Execute tasks one at a time. Load the role file just in time, inspect only through that role, append findings with severity, location, risk, and a concrete fix to `INTERMEDIATE_REVIEW.md`, and mark the task `[x]`. Run cheap, safe verification only; never touch real hardware, services, or the user's system without approval.
   - **Stage 2, parallel mode (optional):** When the client can start sub-agents and Stage 1 yields at least 3 roles or more than 20 files, propose one agent per role per [REVIEW_AGENTS.md](../../REVIEW_AGENTS.md) and wait for the user's approval. Brief each agent with only its role, tasks, range, and paths; merge `roles/*.md`; confirm or refute every `CRITICAL` finding yourself before Stage 3.
   - **Stage 3:** Deduplicate, apply the severity escalation rules, and write `FINAL_REVIEW.md` with the metadata header and a verdict (`APPROVE` / `NEEDS_CHANGES` / `BLOCK`).
5. Do not report formatting or lints the project's tools already enforce.
6. Summarize the verdict and the top findings in chat. Under WORKFLOW.md Phase 5, copy the verdict and findings into the plan's Change Review section and continue with the 5.3 fix-validation cycle when needed. Outside Phase 5, change no code unless the user asks.
