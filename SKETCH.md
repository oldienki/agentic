# SKETCH.md

This document defines the workflow for creating and evolving a design sketch.
A design sketch captures a high-level vision, core principles, rough architecture, and a phased roadmap before formal proposals exist.
The sketch serves as a discussion tool between the user and the agent.

A sketch does not replace a proposal.
A sketch is the default starting point for new work, but it is not required for small changes or when the user explicitly starts at [PROPOSAL.md](PROPOSAL.md).
When a slice of the sketch is ready for implementation, turn that slice into an architecture change proposal under [PROPOSAL.md](PROPOSAL.md).
See [PROCESS.md](PROCESS.md) for how sketches, proposals, validation, and implementation connect.

## Sketch vs. Proposal vs. Architecture

Each document has one distinct role:

| Document | Role | Level of Detail | Execution |
| :--- | :--- | :--- | :--- |
| **Sketch** (`docs/SKETCH.md` or `docs/sketches/<name>.md`) | Target vision across one or more future phases | High-level ideas, boundaries, rough roadmap | Never executed directly; sliced into proposals |
| **Proposal** (`docs/proposals/<name>.md`) | One concrete, implementable architecture change | Exact files, types, trade-offs, test plan | Validated under [VALIDATE.md](VALIDATE.md), then implemented under [WORKFLOW.md](WORKFLOW.md) |
| **Architecture** (`docs/ARCHITECTURE.md`) | Ground-truth state of the implemented system | Verified components, flows, and invariants | Maintained under [REARCHITECT.md](REARCHITECT.md) |

---

## Sketch File Location

Store a single project-wide sketch at `docs/SKETCH.md`.
Multiple active sketches may coexist; store additional or independent sketches under `docs/sketches/<short_readable_name>.md`.

Git tracks sketch files.
Create `docs/` or `docs/sketches/` if the directory does not exist.
Write standard relative Markdown links resolved from the sketch file's directory (`../agentic/SKETCH.md` from `docs/SKETCH.md`, or `../../agentic/SKETCH.md` from `docs/sketches/<name>.md`).

### Naming Convention (Multi-Sketch Projects)

- **Format:** `docs/sketches/<short_readable_name>.md`
- **Rules:**
  - Use `snake_case` for the file name.
  - Keep the name under 40 characters.
  - Do not include dates or version numbers in the file name.
  - Example: `docs/sketches/hil_test_bench.md`

---

## Writing Style Standard

> **Note:** All sketch documents produced under this workflow follow [STYLE.md](STYLE.md).

---

## Phase 1 — Capture Idea and Ground in Context

The user shares a broad idea, product vision, or multi-phase direction.
Do not write the sketch file before discussing the idea with the user.

### 1.1 Summarize the Core Vision

Restate the user's idea in one paragraph.
Capture:
- **Goal:** What the user wants to build or achieve.
- **Motivation:** Why the current system or workflow falls short.
- **Constraints:** Hard requirements such as target platforms, languages, performance limits, or operational boundaries.

### 1.2 Ground in Existing Context

Inspect the repository before asking questions:
- Read `docs/ARCHITECTURE.md` if it exists.
- Read `docs/NOTES.md` if it exists.
- Read existing sketch files in `docs/SKETCH.md` or `docs/sketches/` if they exist.
- Read `docs/TESTING_NOTES.md` if it exists.
- Scan top-level directory layout and manifests to understand existing boundaries and conventions.

Do not over-investigate implementation details in this phase.
Keep exploration at the subsystem level.

---

## Phase 2 — Discuss and Refine with the User

Work with the user to shape the idea through structured dialogue.
This phase iterates until the user agrees the vision is clear enough to record.

### 2.1 Surface Key Design Dimensions

Present concise observations and focused questions covering:
- **Boundaries and non-goals:** What belongs in the vision and what stays out of scope.
- **Major architectural choices:** Component split, ownership, key abstractions, and language or runtime boundaries.
- **Risks and hidden trade-offs:** Assumptions that could block later phases or create costly rework.
- **Natural implementation slices:** How the vision decomposes into independent, deliverable phases.

Propose concrete options with brief pros and cons instead of asking open-ended questions.
Answer discoverable codebase questions yourself rather than asking the user.

### 2.2 Iterate on the Draft Outline

Present a concise outline of the sketch:
- Vision and core principles.
- High-level component topology or data flow.
- Key design decisions and open trade-offs.
- Candidate phased roadmap (ordered slices for future proposals).

Refine the outline based on user feedback until the user confirms the direction and asks to write or update the sketch file.

---

## Phase 3 — Write or Update the Sketch Document

Once the user agrees on the direction, create or update the sketch file.

### 3.1 Select Target Path

- Use `docs/SKETCH.md` for a single project-wide sketch.
- Use `docs/sketches/<short_readable_name>.md` when the project tracks multiple independent sketches.
- If a sketch for this vision already exists, update it in place.

### 3.2 Write the Document

Write the file using the Sketch Document Template below.
Set `Status` to `active` (or `draft` if major sections remain unresolved) and record `Created` and `Updated` dates in ISO 8601 format.
Keep code snippets and config examples illustrative rather than exhaustive.
Do not link to proposal files in `docs/proposals/` or `docs/proposals/done/` (see [STYLE.md](STYLE.md), References in Documentation).

### 3.3 Commit When Ready

Commit the sketch file when the user approves:
```bash
git add docs/SKETCH.md
git commit -m "Add design sketch: <short_readable_name>"
```

Do not push to remote unless the user asks.

---

## Sketch Document Template

Copy [templates/sketch.md](templates/sketch.md) for every new sketch. Omit optional sub-details that do not apply, but keep all numbered sections.
`agentic-lint.py` checks the header fields and the section list.

---

## Phase 4 — Slice into Proposals and Maintain the Living Roadmap

A sketch is a living document throughout its active lifetime.

### 4.1 Handoff to a Proposal

When the user selects one slice from Section 5 (Phased Roadmap) to build:
1. Start the Architecture Change Proposal Workflow in [PROPOSAL.md](PROPOSAL.md).
2. Read the relevant sections of the sketch as input context in `PROPOSAL.md` Phase 1.
3. Refine exact files, interfaces, edge cases, and testing strategy in the proposal rather than bloating the sketch.

### 4.2 Keep the Sketch Current

When a proposal finishes under [WORKFLOW.md](WORKFLOW.md) Phase 6:
- Update the matching roadmap entry in Section 5 from `planned` or `in progress` to `implemented` and list the short implementing commit hashes (for example, `015891d`, `6ecdcac`).
- Update the `Updated` header date.
- Revise target sections if implementation uncovered facts that change future slices.

---

## Sketch Lifecycle

Each sketch holds one of three states:

- **draft:** Early exploration is still underway and core principles or roadmap slices remain unsettled.
- **active:** The vision is agreed; slices are actively turned into proposals and implemented.
- **realized:** Every planned slice in Section 5 is implemented and `docs/ARCHITECTURE.md` captures the live system.

```text
draft ──(user agrees on direction)──> active ──(all slices shipped)──> realized
```

Delete abandoned sketches rather than keeping stale visions in `docs/`.

---

## Anti-Patterns

- **Proposal in disguise:** Specifying every file path, function signature, and unit test inside a sketch. Move concrete implementation details to [PROPOSAL.md](PROPOSAL.md).
- **One-shot dump:** Writing a long sketch file without discussing trade-offs and non-goals with the user first.
- **Direct execution:** Turning a sketch directly into `project/PLAN_<name>.md` without first slicing a validated proposal.
- **Stale roadmap:** Leaving completed slices marked `planned` after implementation lands.

---

## Workflow Summary

```text
User shares high-level idea
      │
      ▼
┌─────────────────────────────────────────┐
│ Phase 1: Capture Idea & Ground Context  │  ← Summarize vision, inspect ARCHITECTURE.md
└────────────────────┬────────────────────┘    and existing sketches
                     ▼
┌─────────────────────────────────────────┐ ◄──────────┐
│ Phase 2: Discuss & Refine with User     │            │ Loop until
│          (Trade-offs, boundaries, slices)│ ───────────┘ user agrees
└────────────────────┬────────────────────┘
                     ▼
┌─────────────────────────────────────────┐
│ Phase 3: Write / Update Sketch Document │  ← Write docs/SKETCH.md or
│          in docs/                       │    docs/sketches/<name>.md
└────────────────────┬────────────────────┘
                     ▼
┌─────────────────────────────────────────┐
│ Phase 4: Slice into Proposals & Sync    │  ← Hand slices to PROPOSAL.md;
│          Living Roadmap                 │    mark shipped slices with commit hashes
└─────────────────────────────────────────┘
```

---

## Completion Criteria

The agent's work on a sketch session is complete when all items are checked:

- [ ] The agent inspected existing architecture docs and sketches before asking questions.
- [ ] Key boundaries, trade-offs, non-goals, and roadmap slices were discussed with the user.
- [ ] The user agreed on the vision before the sketch file was written or overwritten.
- [ ] The sketch file exists at `docs/SKETCH.md` or `docs/sketches/<short_readable_name>.md` with all template sections.
- [ ] The sketch conforms to [STYLE.md](STYLE.md) and contains no links to `docs/proposals/`.
- [ ] Roadmap slices are clearly ordered and sized to become individual proposals under [PROPOSAL.md](PROPOSAL.md).
