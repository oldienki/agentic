<!-- _class: compact -->
<span class="badge">Engineer's Loop in Agentic</span>

# From 7 Personal Steps to One Cycle

```mermaid
flowchart LR
    Idea["Idea"] --> S1["1. Sketch<br/>Vision & Slices"]
    S1 -->|"Pick slice"| S2["2. Proposal<br/>Contract"]
    S1 -.->|"Unknowns"| R["Research<br/>Reality Sync"]
    S2 -.->|"Facts / Bench"| R
    R -.->|"Verdict"| S2
    S2 --> S3["3. Validation<br/>Audit vs Code"]
    S3 -->|"Amend"| S2
    S3 -->|"Clean"| S4["4. Workflow + Review<br/>Plan, Test, Review"]
    S4 --> Sync["Sync<br/>Arch & Sketch"]
```

- **Human leads (Steps 1–4):** shape `Sketch`, pick a slice, verify unknowns via `Research`, lock `Proposal`
- **Agent audits (Step 5):** `Validation` checks the proposal against live code before editing a line
- **Agent executes (Steps 6–7):** `Workflow` builds, runs project tests, commits atomically, and runs `Review`
- **Feedback loop:** each finished slice updates `ARCHITECTURE.md` and refines future `Sketch` slices

<!--
The framework mirrors a real engineer's seven-step workflow: draft idea, pick a small slice, investigate real-world options, formalize changes, verify feasibility, implement, and test with project tooling. Crucially, completed slices feed discoveries back into the living Sketch.
-->
