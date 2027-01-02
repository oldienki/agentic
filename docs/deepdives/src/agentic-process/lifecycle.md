# Lifecycle & Setup

<!-- slide: lifecycle.md#1 -->

**Hannah:** The guide lays out a four-stage lifecycle: sketch, proposal, validation, and implementation, ending with a docs sync. Michael, what makes the validation stage so different from just reading a spec?

**Michael:** Great question, Hannah. Validation checks every cited file, function name, and invariant against the live repository, then runs our document linter to compute a SHA256 fingerprint of the proposal body. If another commit edits any referenced source file before planning starts, the linter flags the validation as stale automatically.

**Hannah:** So no agent starts coding against an outdated specification.

<!-- slide: lifecycle.md#2 -->

**Hannah:** Now, a reader might worry this feels heavy for a tiny bug fix. The guide highlights right-sized rigor — how does it decide how much process a change deserves?

**Michael:** It splits work into three tiers: Trivial, Minor, and Standard. Typos, doc edits, or a localized fix up to ten lines take the Trivial Path — confirm with the user, add a regression test, run the fast gate, and commit.

**Hannah:** And when does the safety net override that?

**Michael:** Whenever a change touches a high-risk category — authentication, public APIs, schemas, concurrency, or infrastructure. Risk Override automatically promotes even a five-line edit to a full Standard plan with stricter verification.

<!-- slide: setup.md#1 -->

**Hannah:** What does onboarding look like for an existing repository?

**Michael:** One idempotent bootstrap command links the master router, registers every skill for local AI clients, creates the gitignored project folder for local plans, and scaffolds a project notes file. You never fork generic rules inside the framework — repo-specific build and test commands live cleanly in project notes.
