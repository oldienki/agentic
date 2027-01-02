# PROPOSAL.md

This document defines the workflow for creating architecture change proposals.
An architecture change proposal is a document that describes a planned change to the system architecture before any code is written.
The proposal lives in `docs/proposals/` until it is implemented or deleted, and uses a human-readable name.

See [PROCESS.md](PROCESS.md) for the full lifecycle connecting design sketches ([SKETCH.md](SKETCH.md)), proposals, validation ([VALIDATE.md](VALIDATE.md)), and implementation ([WORKFLOW.md](WORKFLOW.md)).
When the user asks to validate a proposal, execute the Proposal Validation Workflow defined in [VALIDATE.md](VALIDATE.md), which checks the proposal against the existing codebase for pitfalls, internal conflicts, and high-risk changes.

## Proposal File Location

Active proposal files live in the `docs/proposals/` directory at the repository root.
Multiple active proposals may coexist in `docs/proposals/` concurrently.
Implemented proposals move to `docs/proposals/done/` (see Proposal Lifecycle).
Git tracks proposal files. Proposals are version-controlled documents, unlike local plan files in `project/`.
Create the `docs/proposals/` and `docs/proposals/done/` directories if they do not exist.
Write standard relative Markdown links resolved from `docs/proposals/` (for example, `../../agentic/PROPOSAL.md`).

### Naming Convention

Name each proposal file with a short, human-readable identifier:

- **Format:** `docs/proposals/<short_readable_name>.md`
- **Rules:**
  - Use `snake_case` for the file name.
  - Keep the name under 40 characters.
  - Do not include dates or version numbers in the file name.
  - Example: `docs/proposals/rwlock_for_feed_state.md`

The no-dates rule applies to active proposals only. Archival into `docs/proposals/done/` adds a `<yymmdd>_` prefix (see Proposal Lifecycle).

### Archive Policy

Git tracks `docs/proposals/done/` by default.
A project may exclude the archive from Git. Record that override in `docs/NOTES.md`, and add `docs/proposals/done/` to `.gitignore`.
[WORKFLOW.md](WORKFLOW.md) Phase 6 reads this policy before it archives a proposal.

---

## Writing Style Standard

> **Note:** All proposals produced under this workflow follow [STYLE.md](STYLE.md).

---

## Phase 1 — Intake and Clarification

The user provides the main idea of the architecture change in a prompt.
The agent must not create a proposal document until it resolves every blocking question.

### 1.1 Record the User Intent

Summarize the user's idea in one paragraph. Record:
- **What** the user wants to change.
- **Why** the user wants the change (the problem or motivation).
- **Where** in the system the change applies (which components, modules, or layers).

This summary feeds Sections 1 (Summary) and 2 (Motivation) of the proposal document.

### 1.2 Explore the Current Architecture

Check whether `docs/ARCHITECTURE.md` exists.
If `docs/ARCHITECTURE.md` is missing, run the Architecture Extraction Workflow in [REARCHITECT.md](REARCHITECT.md) first.
If it exists but is stale, apply the Incremental Updates procedure in [REARCHITECT.md](REARCHITECT.md).
Check whether `docs/SKETCH.md` or `docs/sketches/` contains a design sketch covering this change; if so, read the relevant slice as input context (see [SKETCH.md](SKETCH.md)).
A sketch is optional for small changes and when the user explicitly starts at `PROPOSAL.md`.
Read `docs/NOTES.md` (if present) for project-specific engineering constraints and conventions.
Read the existing architecture documentation and relevant source code before asking the user any question.
Consult the stack-specific architecture guide at `agentic/lang/<lang>/<LANG>_ARCHITECT.md` (such as [lang/rust/RUST_ARCHITECT.md](lang/rust/RUST_ARCHITECT.md)).
Read `agentic/lang/<lang>/notes/` (if present) for accumulated, language-specific learnings: conventions, toolchain gotchas, and patterns that inform the proposal.
Use these guidelines to evaluate types, memory layout, concurrency, error boundaries, and invariants.
Answer discoverable questions through codebase exploration instead of asking the user.

### 1.3 Identify Blocking Questions

A blocking question is a gap that changes the proposal's scope, trade-offs, or implementation plan depending on its answer.
Classify each question:
- **Discoverable:** The codebase, existing documentation, or version control history contains the answer. Answer it through exploration. Do not ask the user.
- **Empirical:** Static reading cannot settle whether a framework API, closed-source SDK, kernel/OS capability, network topology, or algorithm behaves as assumed. Recommend running [RESEARCH.md](RESEARCH.md) (`/research`) as an isolated spike and recording the pinned verdict in `docs/research/<slug>.md` before locking proposal terms.
- **Blocking:** Only the user can resolve the answer. Ask the user.

### 1.4 Ask the User

Present every blocking question to the user in a single, structured list.
Do not proceed to Phase 2 until the user resolves every blocking question.

---

## Phase 2 — Propose Changes and Iterate

The agent drafts the proposed change terms and presents them to the user for review.
This phase iterates until the user agrees and requests no further improvements.

### 2.1 Draft the Proposal Terms

Prepare a concise summary of the proposed architecture change. Apply domain constraints from the language-specific architecture guide. Include:
- **Scope:** What the change includes and what it excludes.
- **Affected components:** Which modules, layers, or external integrations the change touches.
- **Key decisions:** The primary architectural choices the proposal makes.
- **Trade-off summary:** The main benefits and costs, in brief.
- **High-level implementation approach:** How a future implementation would proceed, in broad strokes.
- **Approach rationale:** Why this approach was chosen over alternatives, in terms an implementer without prior context can understand.
- **Key references:** Documentation, source files, or external material the implementer should read first.

### 2.2 Present to the User

Present the draft terms to the user in a readable format.
Ask the user to confirm, reject, or request changes.

### 2.3 Iterate

If the user requests changes or rejects the terms:
1. Update the draft terms.
2. Present the revised terms to the user.
3. Repeat until the user agrees and states that no further improvements are needed.

Do not proceed to Phase 3 until the user explicitly agrees.

---

## Phase 3 — Create the Proposal Document

Once the user agrees to the terms and requests no further improvements, the agent creates the proposal file.

### 3.1 Choose the File Name

Derive a short, human-readable name from the proposal's subject.
Check `docs/proposals/` for name collisions. If the name is taken, append a distinguishing qualifier that narrows scope or aspect (for example, `rwlock_for_feed_state_orders.md`). Do not use dates or version numbers as qualifiers.

### 3.2 Write the Proposal File

Create the file at `docs/proposals/<short_readable_name>.md` using the Proposal Document Template below.
Set the initial status to `created` and the `Created` field to the current ISO 8601 date.
If a proposal file for this change already exists in `docs/proposals/`, update it in place instead of creating a new file.
The document must contain every section in the template.

### 3.3 Commit the Proposal

Stage and commit the proposal file:
```bash
git add docs/proposals/<short_readable_name>.md
git commit -m "Add architecture proposal: <short_readable_name>"
```

Do not push to remote unless the user asks.

---

## Proposal Document Template

Copy [templates/proposal.md](templates/proposal.md) for every new proposal. Keep every numbered section, even when a section is short.
`agentic-lint.py` checks the header fields and the section list.

---

## Proposal Lifecycle

Each proposal has exactly one of two states:

- **created:** The proposal exists in `docs/proposals/` and awaits implementation. A proposal remains in this state only until it is implemented or deleted.
- **implemented:** The associated plan in `project/` finished under `agentic/WORKFLOW.md` Phase 6. The proposal file moves to `docs/proposals/done/<yymmdd>_<name>.md`, where `<yymmdd>` is the implementation date, so the `done/` directory sorts by finalization date. Its Status is set to `implemented` and its `Implemented` field records the completion date.

```text
created ──(plan finished)──> implemented   [file moves to docs/proposals/done/<yymmdd>_<name>.md]
created ──(user discards)──> deleted       [file removed from docs/proposals/]
```

While a proposal is `created`, amend it in place at the user's request — including when a newer idea replaces it, and when validation findings under [VALIDATE.md](VALIDATE.md) are resolved. Do not keep replaced or rejected proposals; delete them.
An `implemented` proposal is a historical record. Do not amend it; write a new proposal instead.

When a proposal is implemented, move every fact that readers need into the documentation and cite the implementing commits by hash. Documentation never links to a proposal (see [STYLE.md](STYLE.md), References in Documentation).

When the user triggers the Planning and Execution Workflow to implement a proposal:
- The plan file in `project/PLAN_<name>.md` must reference the proposal file in its Feature Summary.
- Transfer tasks from Section 6 and invariant checks from Section 8 into the plan file.
- Carry the guidance from Section 7 (rationale, prerequisites, tips, references) into the plan file so the implementer has it at hand during execution.
- `agentic/WORKFLOW.md` Phase 6 moves the proposal to `docs/proposals/done/` when the plan is finalized.

---

## Workflow Summary

```text
User provides architecture change idea
      │
      ▼
┌─────────────────────────────────────────┐
│ Phase 1: Intake and Clarification       │  ← Explore codebase, check ARCHITECTURE.md,
└────────────────────┬────────────────────┘    consult stack-specific guide, ask blocking items
                     ▼
┌─────────────────────────────────────────┐ ◄──────────┐
│ Phase 2: Propose Changes and Iterate    │            │ Loop until
│          (Draft terms, user reviews)    │ ───────────┘ user agrees
└────────────────────┬────────────────────┘
                     ▼
┌─────────────────────────────────────────┐
│ Phase 3: Create Proposal Document       │  ← Write file in docs/proposals/
│          in docs/proposals/             │    and commit to Git
└─────────────────────────────────────────┘
```

---

## Completion Criteria

The agent's work is complete when all items are checked:

- [ ] The agent confirmed `docs/ARCHITECTURE.md` exists or created it via `agentic/REARCHITECT.md`.
- [ ] The agent consulted the language-specific architecture guide (`agentic/lang/<lang>/<LANG>_ARCHITECT.md`) and the notes in `agentic/lang/<lang>/notes/` (when present).
- [ ] Every blocking question is resolved.
- [ ] The user agreed to the proposal terms and requested no further improvements.
- [ ] The proposal file exists at `docs/proposals/<short_readable_name>.md` with Status `created` and a `Created` date.
- [ ] The proposal file contains every section from the Proposal Document Template.
- [ ] The proposal explains the chosen approach, practical tips, and references well enough that an implementer without the author's context can execute it.
- [ ] The proposal conforms to [STYLE.md](STYLE.md).
- [ ] No document in `docs/` or README file links to the proposal.
- [ ] The proposal file is committed to Git.
