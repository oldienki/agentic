# Workflow, Review & Daily Use

<!-- slide: execution.md#1 -->

**Hannah:** Now we're in Stage 4, autonomous execution. How does the agent stay on track across long tasks or context resets?

**Michael:** First, state lives on disk. The agent creates one active local plan per branch inside the untracked project folder, splitting fixed task specs from live execution logs so a resumed session picks up right where it stopped. Each code task follows the Testing Triad — happy path, edge cases, and negative cases — runs real project verification gates from Fast to Dependency to Final using the repository's testing notes, and lands an atomic commit.

**Hannah:** And what stops the agent from looping forever when a test fails?

**Michael:** A hard circuit breaker, Hannah. The agent classifies every failure first — baseline, environment, dependency, or flaky tests never burn retry budget. Only real implementation failures count, and after two failed fix attempts in a row, the agent must stop, mark the plan blocked, log the evidence, and call the human back in.

<!-- slide: execution.md#2 -->

**Hannah:** Once all tasks pass, the agent still doesn't ship immediately — it runs Phase 5 change review. Why not just ask it to inspect its own diff?

**Michael:** Because single-pass self-review suffers from confirmation bias. Instead, Review runs in three stages: routing the diff by specialist language roles — like concurrency, unsafe soundness, process safety, or systems architecture — running each role's checklist independently, and synthesizing one final report. If two roles independently flag warnings on the same code region, it auto-escalates to critical. Optional parallel sub-agents even review in a completely clean context. Fixes go through a shortened two-iteration loop, followed by a Final gate, proposal archival, and architecture sync.

<!-- slide: practice.md#1 -->

**Hannah:** Be honest, Michael — nobody wants to write four documents for a five-line typo fix. How does this scale day to day?

**Michael:** You only pay for the rigor you need. Typos, comments, or fixes up to ten lines in one file take the Trivial Path: confirm with the user, add a regression test, pass the Fast gate, one commit. Local edits up to fifty lines use a reduced Minor plan. Big changes start at Sketch or Proposal. The one smart safeguard is Risk Override: touching security, public APIs, database schemas, concurrency, or deployment infrastructure automatically upgrades even a tiny edit to a full Standard plan.

<!-- slide: practice.md#2 -->

**Hannah:** And how hard is it to adopt in an existing repository?

**Michael:** One idempotent bootstrap command links the router file, registers the skills, and creates the local project folder without forking generic framework rules. Host-specific build commands and test tiers live in project notes and testing notes. Yes, there are real trade-offs — upfront specs take minutes, local plans aren't shared in Git, and permanent docs never link to temporary proposals. But moving human effort upstream to slicing, reality checks, and clear contracts is what turns AI coding into a predictable engineering pipeline.

**Hannah:** Thanks, Michael — that makes the whole lifecycle click.
