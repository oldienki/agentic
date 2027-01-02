# Control Points, Research & Validation

<!-- slide: control.md#1 -->

**Hannah:** You call Sketch and Proposal the two main human control points. How do you keep them from overlapping?

**Michael:** A Sketch is purely about direction — goals, non-goals, rough boundaries, and an ordered roadmap of candidate slices. You never execute a Sketch directly, which keeps it cheap to revise when reality surprises you. A Proposal is the opposite: it locks down one cohesive slice. The agent reads live code and language architecture guides first, asks only blocking questions, and writes a self-contained contract covering touched files, trade-offs, invariants, and tests.

**Hannah:** So once I approve the Proposal, I'm stepping back from the keyboard?

**Michael:** That's the exact handoff boundary. Everything downstream is built so even a fresh agent session can execute without guessing your intent.

<!-- slide: control.md#2 -->

**Hannah:** What happens when static code reading can't answer a critical question — like whether an algorithm hits its latency budget or whether a kernel feature actually works on target hardware?

**Michael:** That's where on-demand Research kicks in, Hannah. Instead of trusting model memory, the agent climbs an isolation ladder: host userspace for API probes and release benchmarks, Linux namespaces or Docker for virtual networks with veth and netem, or lightweight QEMU and KVM virtual machines when kernel config or hardware matters.

**Hannah:** And it doesn't pollute the real codebase while experimenting?

**Michael:** Never. Throwaway harnesses stay isolated in an untracked local research folder. The agent must run a negative or sanity control before trusting numbers, compute real median and tail percentiles with the research stats helper, write a pinned report with a clear feasible or infeasible verdict, and tear down every container or VM cleanly.

<!-- slide: validation.md#1 -->

**Hannah:** Even after research and a careful Proposal, specs still drift or miss callers. How does Stage 3, Validation, catch that before coding?

**Michael:** Validation runs a read-only three-part audit against the live repository. It verifies every referenced file, symbol, caller, and toolchain requirement, checks for collisions with other waiting proposals or active plans, and hunts for concurrency, migration, or test-gap pitfalls. When everything checks out, it stamps a Validation Record with the commit hash and a SHA256 fingerprint of the proposal body. If newer commits touch those files later, the linter flags the spec as stale before a single edit happens.
