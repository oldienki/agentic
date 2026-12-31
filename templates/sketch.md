# Design Sketch: <Human-Readable Title>
<!-- Link base: write standard relative Markdown links resolved from this file's directory (docs/ or docs/sketches/). -->

> **Note:** This sketch follows the workflow defined in [SKETCH.md](../agentic/SKETCH.md).

- **Author:** <name or agent session>
- **Created:** <ISO 8601 date>
- **Updated:** <ISO 8601 date>
- **Status:** draft | active | realized

## 1. Vision and Goals

One-paragraph summary of the target system or capability, followed by numbered core goals.

## 2. Core Principles and Constraints

List non-negotiable engineering principles, platform constraints, language splits, and operational boundaries.

## 3. High-Level Architecture

Describe the target components, responsibilities, and interactions at subsystem level.
Include illustrative directory layouts, interface tables, or config sketches where they clarify boundaries.

```mermaid
flowchart TD
    %% Target component topology (follow Mermaid conventions in REARCHITECT.md)
```

## 4. Key Design Decisions and Trade-offs

List the major architectural choices made during discussion, along with accepted trade-offs and rejected directions.

## 5. Phased Roadmap

Break the vision into ordered, cohesive slices. Each slice becomes one proposal under `agentic/PROPOSAL.md`.

1. **<Slice 1 Title>** *(planned | in progress | implemented: `<hash1>`, `<hash2>`)*:
   - Brief scope of the slice and what it delivers.
2. **<Slice 2 Title>** *(planned)*:
   - Brief scope of the slice and what it depends on.

## 6. Out of Scope and Non-Goals

Explicitly state what this vision excludes so future proposals do not drift.

## 7. Open Questions and Future Ideas

List unresolved questions, deferred capabilities, and speculative directions for later discussion.
