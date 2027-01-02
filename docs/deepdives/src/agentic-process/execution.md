# Execution & Trade-offs

<!-- slide: execution.md#1 -->

**Hannah:** Once a validated proposal enters implementation, what keeps an agent disciplined task by task?

**Michael:** First, each Git branch allows at most one active local plan, stored outside Git history so resumed sessions pick up right where work paused without polluting commits. Second, every executable task requires Testing Triad coverage — happy path, edge cases, and negative cases — checked through tiered gates from fast package tests up to the full build.

**Hannah:** And if a fix still fails twice?

**Michael:** The circuit breaker halts execution, marks the task blocked, and returns control to the user. Baseline or host environment issues are classified separately so a flaky tool never burns the two-retry implementation budget.

<!-- slide: execution.md#2 -->

**Hannah:** Earlier you mentioned self-review blindness. How does Phase Five catch what a single pass misses?

**Michael:** Instead of asking one pass to approve its own diff, the review splits into specialist roles — security, concurrency, systems architecture, and process safety — optionally running parallel subagents with clean context. In our real runs, that caught subtle sanitizer and path-validation edge cases before archival, while the linter enforces zero broken proposal links.

<!-- slide: tradeoffs.md#1 -->

**Hannah:** To wrap up, Michael — what is the honest trade-off of adopting this process?

**Michael:** You invest a few minutes up front to validate specs and keep permanent docs free of links to temporary proposals, Hannah. In return, links never rot, resumed sessions stay aligned, and the same skill structure scales beyond coding to articles, multilingual slidecasts, local audio deep dives, and binary analysis.

**Hannah:** Clear, grounded, and repeatable. Thanks Michael — and thanks everyone for listening!
