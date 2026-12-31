> **Note:** This plan is executed according to the strict workflow rules defined in [WORKFLOW.md](../agentic/WORKFLOW.md).

- **Branch:** `<branch>`
- **Base Commit:** `<short_hash>`
- **Owner:** <user or agent session>
- **Status:** `active`
- **Tier:** `standard` | `minor`
- **Risk Tier:** `normal` | `high:<category>[,<category>]`
- **Verification Tier:** `fast` | `dependency`
- **Last Update:** <ISO 8601 timestamp>

# Plan: <Human-Readable Title>
<!-- Link base: write standard relative Markdown links resolved from this file's directory (project/). -->
<!-- A Minor change plan keeps only Feature Summary and Execution Tasks. A High-Risk plan keeps every section. -->

## 1. Feature Summary

<!-- One paragraph: what is built and why. Reference the proposal file when the plan implements one. Record resolved clarifications, safe assumptions, and the matched High-Risk Category. -->

## 2. Scope

<!-- What the plan includes, and what it explicitly excludes. -->

## 3. Architecture & Technical Blueprint

<!-- Architectural decisions, data structures, type signatures, and module boundaries. Enough detail for a fresh session to understand the design without prior chat context. Carry over the proposal's Implementation Guidance (rationale, prerequisites, tips, references). -->

## 4. Testing Strategy

<!-- Happy path, edge cases, failure modes, property or snapshot tests where they apply. When docs/TESTING_NOTES.md exists, plan e2e coverage on its existing suites and name the suites this plan extends or adds. -->

## 5. Execution Tasks

<!-- Ordered tasks. Split a plan that exceeds roughly ten tasks into several plans, one per independently committable unit. -->

- [ ] **Task 1: <Short description>**
  - **Specification (Defined in Phase 2):**
    - **Goal:** What the task accomplishes and why.
    - **Files to touch:** Files the task creates or modifies.
    - **Technical Details & Contracts:** Data structures, API signatures, and core algorithms.
    - **Triad Test Plan:** Happy path, edge case, and negative test scenarios to write.
  - **Execution Log (Updated in Phases 3-4):**
    - **Status:** `pending` | `in_progress` | `completed` | `blocked` | `skipped`
    - **Date:** ISO 8601 timestamp of completion.
    - **Changes & Decisions:** Key decisions, trade-offs, and deviations from the specification, with dates.
    - **Exposed APIs & Artifacts:** New public types, functions, modules, or interfaces (reference for later tasks in a fresh context).
    - **Verification:** Selected gate, commands, and results.

## 6. Dependencies

<!-- Packages, modules, or external systems the plan affects. -->

## 7. Acceptance Criteria

<!-- How to know the work is complete, including the tests that must pass. Transfer invariant checks from the proposal's Testing Strategy. -->

## 8. Discovered Gotchas & Constraints

<!-- Running log: pre-existing worktree changes, baseline failures, toolchain constraints, out-of-plan Trivial commits, unwritten conventions. -->

<!-- Phase 5 appends a `## Change Review` section. Phase 6 appends a `## Final Verification` section. -->
