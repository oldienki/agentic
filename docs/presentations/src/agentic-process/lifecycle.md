<span class="badge">Lifecycle • Step 1 / 2</span>

# Four-Stage Lifecycle + Docs Sync

```mermaid
flowchart LR
    Idea["User Idea"] --> S1["1. Sketch<br/>Vision & Roadmap"]
    S1 --> S2["2. Proposal<br/>Concrete Slice"]
    S2 --> S3["3. Validation<br/>Check vs Code"]
    S3 -->|Amend| S2
    S3 -->|Clean| S4["4. Implement<br/>Plan & Review"]
    S4 --> Sync["Sync Docs<br/>Arch & Sketch"]
```

- **Sketch (`docs/sketches/`)** — high-level vision and roadmap; never executed directly
- **Proposal (`docs/proposals/`)** — self-contained spec, design decisions, and test plan
- **Validation (`VALIDATE.md`)** — audits claims vs live code and stamps SHA256 fingerprint
- **Implement (`WORKFLOW.md`)** — local `PLAN_*.md`, Triad tests, multi-pass review, archive

<!--
Each stage produces one focused artifact. Sketches explore direction cheaply; proposals lock down one concrete slice; validation audits every cited file and invariant before code is written; implementation executes atomically and finishes by syncing docs/ARCHITECTURE.md and the sketch roadmap.
-->

---

<!-- _class: compact -->
<span class="badge">Lifecycle • Step 2 / 2</span>

# Right-Sized Rigor & Risk Override

| Task Type | Entry Point | What Runs |
| :--- | :--- | :--- |
| New subsystem / multi-phase | Stage 1 (`/sketch`) | Full `1 → 2 → 3 → 4` lifecycle |
| Next slice or small arch change | Stage 2 (`/proposal`) | `2 → 3 → 4` |
| Small bug fix / local refactor | Stage 4 (`/implement`) | **Minor** (1 file, ≤50 lines) or **Standard** |
| Typo, doc tweak, or ≤10-line fix | **Trivial Path** | Confirm → regression test → Fast gate → 1 commit |
| Standalone PR or branch audit | `/review` | 3-stage role-based review only |

<div class="callout warn">
<strong>Risk Override:</strong> Touching security/auth, public APIs, DB schemas, concurrency/shared state, or deployment infra automatically promotes any change to a <strong>Standard</strong> plan.
</div>

<!--
Rigor scales to match change size and risk. Trivial edits skip formal plans after explicit user confirmation, while a 5-line edit touching authentication or shared locks automatically upgrades to a full Standard plan with stricter verification.
-->
