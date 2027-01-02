# Why Structure Matters

<!-- slide: title -->

**Alex:** Welcome everyone! Today we are unpacking the agentic development process — a practical way to turn fast, messy AI coding sessions into predictable engineering.

**Maya:** Glad to be here. The goal is simple: keep the speed of coding agents while eliminating the surprise regressions and context amnesia.

**Sam:** Hold on — every workflow sounds neat on a cover slide. I am here to ask where this actually saves time instead of adding paperwork.

<!-- slide: problem.md#1 -->

**Alex:** Fair challenge! Let's look at why unstructured AI sessions break down in the first place.

**Maya:** We keep seeing the same five failure modes. Agents jump into edits before scope agrees, forget earlier decisions after context resets, and get stuck in speculative fix loops that sometimes weaken tests just to turn a build green.

**Sam:** And single-pass self-reviews are the worst offender. Asking the same model that just wrote a patch to bless its own diff almost always misses boundary bugs.

**Maya:** Exactly. That is why the framework rests on three pillars: progressive commitment, disk-backed state that survives context resets, and hard automated guardrails.
