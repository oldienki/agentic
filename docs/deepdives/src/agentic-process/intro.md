# The Core Problem & Lifecycle

<!-- slide: title -->

**Hannah:** Hi, I'm Hannah, and today we're breaking down the Agentic Development Process — why it was built, where humans actually stay in control, and how to use it day to day. We're sticking strictly to the software development loop, leaving documentation and standalone reverse engineering for another time.

**Michael:** Great to be here, Hannah. The whole framework was designed as a direct mirror of how an experienced engineer actually builds complex systems, just formalized enough that an AI agent can run the execution leg reliably.

<!-- slide: problem.md#1 -->

**Hannah:** Let's start with the core tension. Why does handing a complex feature to an AI coding agent in one big session almost always go sideways?

**Michael:** Because real engineering isn't linear. You never see the final design on line one — as you build, your understanding of what and how to implement keeps evolving. In a giant session, scope balloons, hidden architectural choices sneak into code, and chat history loses context. Worse, models guess OS or performance facts from memory, spiral into speculative fix loops, and do shallow self-reviews.

**Hannah:** So the fix isn't babysitting every line of code?

**Michael:** Exactly. The highest-leverage human checkpoint is picking a small, localized slice and formalizing it before code is written. Once boundaries are crisp, an agent can run autonomously — provided the process includes reality checks, spec validation, project test gates, and role-based review.

<!-- slide: lifecycle.md#1 -->

**Hannah:** Look at how cleanly that maps onto the seven steps an engineer already follows: sketching an idea, picking a small feature, investigating options, formalizing changes, checking feasibility, implementing, and verifying with project tests.

**Michael:** Right — in agentic, those become four core stages plus on-demand research. Humans drive the Sketch and Proposal, pull in Research whenever real-world facts are uncertain, and then hand off to Validation and Workflow. And notice the dotted feedback loop at the end: every finished slice updates the architecture map and refines the living Sketch before you pick the next slice.
