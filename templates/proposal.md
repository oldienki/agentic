# Architecture Proposal: <Human-Readable Title>
<!-- Link base: write standard relative Markdown links resolved from this file's directory (docs/proposals/). -->

> **Note:** This proposal follows the workflow defined in [PROPOSAL.md](../../agentic/PROPOSAL.md).

- **Author:** <name or agent session>
- **Created:** <ISO 8601 date>
- **Status:** created
- **Implemented:** <ISO 8601 date — set only when the proposal moves to `docs/proposals/done/`>

## 1. Summary

One-paragraph description of the proposed architecture change and the problem it solves.

## 2. Motivation

Explain the problem, limitation, or opportunity that drives this proposal.
Reference specific files, modules, or architectural debt from `docs/ARCHITECTURE.md` where applicable.

## 3. Current Architecture

Describe the relevant parts of the current system that the proposal changes.
Include only the components, data flows, and invariants the proposal affects.

```mermaid
%% Current state diagram (optional — follow Mermaid conventions in REARCHITECT.md)
```

## 4. Proposed Changes

Describe how the architecture must change, and explain **why** the chosen approach is the right one.
Write for an implementer who has no prior context: they may be a less capable model, a model with a different knowledge set, or a person unfamiliar with the problem domain. Do not assume the reader knows the technologies, patterns, or codebase conventions involved.
Cover each of the following:
- **Structural changes:** New, removed, or reorganized modules, layers, or components.
- **Data and type changes:** New types, changed interfaces, or modified serde boundaries.
- **Concurrency and state changes:** New synchronization strategies, channels, or state ownership.
- **Integration changes:** New or modified external integrations, protocols, or trust boundaries.

```mermaid
%% Proposed state diagram (optional — follow Mermaid conventions in REARCHITECT.md)
```

## 5. Trade-offs

List the benefits and costs of the proposed change.

### Benefits
- **[Benefit]:** Description and impact.

### Costs and Risks
- **[Cost or Risk]:** Description, impact, and mitigation.

### Alternatives Considered
- **[Alternative]:** Description and reason for rejection.

## 6. Implementation Plan

Describe how the change can be implemented.
Break the work into ordered phases or tasks. For each:
- **Goal:** What the phase accomplishes.
- **Files to touch:** Which files the phase creates or modifies.
- **Approach:** The key technical steps, explained concretely enough that an implementer without prior context can execute them. Where a step relies on a non-obvious technique or tool, briefly explain how to apply it rather than only naming it.
- **Tips and hints:** Practical guidance for the implementer: common pitfalls, gotchas, ordering constraints, commands to run, and what to check when something goes wrong.
- **References:** Links or paths to documentation, existing code examples in the repository, or external material the implementer should consult for the step. Prefer specific anchors (file paths, function names, doc section titles) over generic pointers.

Reference the Planning and Execution Workflow (`agentic/WORKFLOW.md`) as the process for executing the implementation.
Architecture proposals typically trigger High-Risk Categories as defined in `agentic/WORKFLOW.md` (concurrency or shared state, public API or interface, database schema or migration).
These require the Standard change plan tier in `project/PLAN_<name>.md`.
Tasks listed here become execution tasks in `PLAN_<name>.md`.
Note: `project/` plan files are local-only and not tracked by Git. Reference them by name, not by link.

## 7. Implementation Guidance

Provide a self-contained briefing for whoever implements this proposal. Assume the implementer does not share the author's knowledge. Include:
- **Approach rationale:** Why the proposed approach was chosen, in plain terms. Explain the key idea behind each major decision so the implementer can recognize when reality diverges from the plan and adapt correctly instead of improvising.
- **Prerequisites:** Concepts, technologies, or codebase areas the implementer must understand before starting, with pointers to where to learn or read about them (docs, source files, external references).
- **Tips and hints:** Cross-cutting practical advice not tied to a single task: conventions to follow, mistakes to avoid, useful commands, debugging hints.
- **Reference material:** A consolidated list of documentation references — internal docs, key source files, external specifications or guides — with a one-line note on what each is useful for.

## 8. Testing Strategy

If `docs/TESTING_NOTES.md` exists at the repository root, read it before writing this section. It documents the project's existing end-to-end testing infrastructure (topology, runner scripts, test suites, timing expectations) and how e2e tests validate a plan. Plan e2e coverage on top of that existing infrastructure instead of inventing new harnesses.

Describe how the change can be tested. Cover:
- **Unit tests:** Which modules or functions need new tests.
- **Integration tests:** Which cross-component or API boundary tests the change requires.
- **End-to-end tests:** Which existing e2e suites or test files (per `docs/TESTING_NOTES.md`, when present) the change extends or adds, and which acceptance criteria they express.
- **Invariant checks:** Which architectural invariants the change introduces, modifies, or removes.
- **Migration or rollback tests:** Apply when the change alters data layout, storage, or public API.

These invariant and test checks become Acceptance Criteria in `project/PLAN_<name>.md` (local-only file; reference by name, not by link).

## 9. Open Questions

List questions that remain unresolved at the time of writing.
Mark each as `blocking` or `non-blocking`.

<!-- VALIDATE.md appends a `## Validation Record` section here after validation. -->
