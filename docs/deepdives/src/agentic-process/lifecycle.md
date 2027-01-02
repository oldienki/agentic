# Lifecycle & Setup

<!-- slide: lifecycle.md#1 -->

**Alex:** Walk us through the four stages. How does an idea actually become merged code?

**Maya:** Stage one is a cheap design sketch to explore direction and slice a roadmap — never executed directly. Stage two locks down one concrete slice in a self-contained proposal. Stage three is validation: auditing every cited file and invariant against live code, then stamping a SHA256 fingerprint.

**Sam:** Why bother with a SHA256 stamp if we already reviewed the spec?

**Maya:** Because another commit often lands while a spec sits open. The linter detects drift automatically and forces a quick re-check before a single line of code is written. Stage four executes atomically and finishes by syncing architecture docs.

<!-- slide: lifecycle.md#2 -->

**Sam:** Alright, that makes sense for a new subsystem. But what if I just need to fix a five-line typo or a tiny off-by-one bug?

**Alex:** That is where right-sized rigor comes in.

**Maya:** Typos, doc edits, and localized fixes up to ten lines take the Trivial Path: confirm with the user, add a regression test, run the fast gate, and commit. No proposal or plan needed.

**Sam:** Unless that five-line fix touches authentication or a shared lock?

**Maya:** Spot on. Risk Override automatically promotes any change touching security, public APIs, schemas, concurrency, or infrastructure to a full Standard plan.

<!-- slide: setup.md#1 -->

**Alex:** How painful is it to wire this into an existing repository?

**Maya:** One idempotent bootstrap command links the master router, registers all client skills, and creates a starter project notes file. You never fork generic rules inside the framework folder — repository quirks and build commands stay cleanly isolated in project notes.
