<!-- _class: compact -->
<span class="badge">Validation Before Code</span>

# Stage 3: Stress-Testing the Proposal

<div class="two-cols">
<div>

### Three-Part Audit (`VALIDATE.md`)
- **Factual check:** verify every file, symbol, caller, and toolchain capability in live code
- **Conflict check:** align sections, check other active proposals, in-flight plans, and `docs/NOTES.md`
- **Risk hunt:** concurrency hazards, migration paths, partial failure, silent breakage, test gaps

</div>
<div>

### Freshness Guard

<div class="callout">
<strong>Validation Record:</strong> Stamps the verified Git commit hash and a <strong>SHA256 body fingerprint</strong> at the end of the proposal.
</div>

- Multiple proposals can wait in `docs/proposals/` simultaneously
- Before coding starts, `agentic-lint.py` flags stale specs if newer commits changed referenced files

</div>
</div>

<!--
Validation never edits source code. It catches wrong assumptions, missing callers, and cross-proposal collisions while fixes still take minutes in Markdown instead of hours across ten commits.
-->
