# Execution & Trade-offs

<!-- slide: execution.md#1 -->

**Alex:** Let's zoom into implementation itself. What keeps an agent from spinning its wheels for an hour?

**Maya:** Each branch allows at most one active local plan stored outside Git history. Every executable task requires Testing Triad coverage — happy path, edge cases, and negative cases — verified through tiered gates from fast package checks up to the full build.

**Sam:** And what if a fix still fails twice in a row?

**Maya:** The circuit breaker stops immediately, marks the task blocked, and hands control back to the developer. Even better, baseline and environment failures are classified separately so a flaky host tool never eats the implementation retry budget.

<!-- slide: execution.md#2 -->

**Alex:** You mentioned self-review blindness earlier. How does phase five fix that?

**Maya:** Instead of one vague review pass, the diff goes through specialized roles — security, concurrency, systems architecture, and process safety — optionally in parallel subagents with clean context. In our real dogfood runs, that caught subtle sanitizer and path-validation gaps before archival.

<!-- slide: tradeoffs.md#1 -->

**Sam:** Stepping back, what is the honest trade-off here?

**Maya:** You pay a small upfront cost to validate specs and keep temporary proposals out of permanent docs so links never rot. In return, resumed sessions pick up seamlessly, and the same skill discipline scales beyond coding to articles, multilingual slidecasts, local audio deep dives, and binary analysis.

**Alex:** Crisp, grounded, and repeatable. Thanks Maya and Sam — and thanks for listening!
