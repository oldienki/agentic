<!-- _class: compact -->
<span class="badge">Daily Use • 1 / 2</span>

# Scaling Rigor Without Bureaucracy

| Task Type | Entry | What Runs |
| :--- | :--- | :--- |
| Typo or ≤10-line fix | **Trivial Path** | Confirm → test → Fast gate → 1 commit |
| Local fix (≤50 lines) | **Minor Plan** | Reduced plan + Triad tests + gates |
| Slice / local arch change | `/proposal` | `Proposal → Validate → Workflow` |
| New feature / subsystem | `/sketch` | `Sketch → Research → Proposal → Workflow` |
| Unknowns or PR audit | `/research` · `/review` | Isolated spike or 3-stage role review |

<div class="callout warn">
<strong>Risk Override:</strong> Security/auth, public APIs, DB schemas, concurrency, or deploy infra always promote to a full <strong>Standard</strong> plan.
</div>

<!--
Process rigor matches change size and risk. Small fixes skip formal documents altogether, while a 5-line edit to locking or authentication automatically triggers full Standard verification.
-->

---

<!-- _class: compact -->
<span class="badge">Daily Use • 2 / 2</span>

# One-Command Setup & Honest Trade-offs

<div class="two-cols">
<div>

### Connect Any Repo

```bash
$ just -f agentic/Justfile bootstrap --init-notes
```

- Symlinks `AGENTS.md`, links skills, creates untracked `project/`
- **`agentic/`** stays generic across repos
- **`docs/NOTES.md`** & **`TESTING_NOTES.md`** hold project rules and real test tiers

</div>
<div>

### Conscious Trade-offs
- **Upfront spec vs rework:** costs minutes early, saves hours of tangled commits
- **Local plans stay untracked:** clean Git history; durable facts move to `ARCHITECTURE.md`
- **No proposal links in `docs/`:** state facts directly + cite short commit hashes
- **Circuit breaker & deep review:** trade raw speed for trustworthy autonomy

</div>
</div>

<!--
Connecting agentic to a repository takes one idempotent bootstrap command. Every guardrail carries a real trade-off, shifting human effort to where it has the highest leverage: choosing slices, verifying reality, and locking clear contracts.
-->
