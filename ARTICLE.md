# ARTICLE.md — Technical Article Writing Workflow

This document defines the workflow for writing human-facing technical articles and topic pages inside `docs/`.
An article explains a system component, architectural idea, or engineering problem so a human reader grasps the core principle without wading through exhaustive specifications.

## Article vs. Technical Document

Technical documents and technical articles serve different audiences and goals. Do not write one in the style of the other.

| Aspect | Technical Document (`ARCHITECTURE.md`, proposals, specs) | Technical Article (`docs/articles/<slug>.md`) |
| :--- | :--- | :--- |
| **Primary audience** | AI agents and implementers who need exact rules | Humans: engineers, newcomers, reviewers, stakeholders |
| **Purpose** | Define *what*, *why*, and *how* with zero ambiguity | Transfer a clear mental model and intuition |
| **Level of detail** | Exhaustive: exact formats, schemas, contracts, edge cases | Essential only: core idea, general mechanism, main pitfalls |
| **Writing style** | Strict specification prose ([STYLE.md](STYLE.md)) | Natural, readable prose tailored to human comprehension |
| **Source & spec details** | Stated directly and completely in the document | Summarized in principle, with links to docs and source code |

**Rule of thumb:** A technical document formalizes a system unambiguously; an article explains to a person what they are dealing with, what matters most, and where to look next for exact details.

---

## File Location & Naming

Articles live inside `docs/` and are tracked by Git.

- **Default location:** `docs/articles/<slug>.md`
- **Alternative location:** `docs/<slug>.md` when the project keeps flat topic pages directly under `docs/`.
- **Naming rules:**
  - Use a short, readable `<slug>` (for example, `i18n-overview.md` or `cache_invalidation.md`).
  - Match the naming convention (`kebab-case` or `snake_case`) already used in `docs/`.
  - Do not include dates or version numbers in the filename.
- **Article language:** Write the article in the language the user requests (default to English when unspecified).
- **Links:** Use standard relative Markdown links from the article file to existing technical documents and source files so readers can jump straight to the details. Never link to a proposal (see [Proposals and Commits](#proposals-and-commits)).

---

## Writing Style (Adapted for Humans)

Technical articles **do not** enforce the rigid ASD-STE100 constraints in [STYLE.md](STYLE.md). Do not apply the 25-word sentence limit or the strict ban on synonyms when writing an article.

Instead, optimize for clarity and human readability:

- **Lead with the problem.** Establish *why* something exists before explaining *how* it works.
- **Prefer plain formulations.** Explain mechanisms in straightforward terms and use short analogies when they make an abstract idea click.
- **Keep only necessary details.** Include every fact needed to understand the concept, and leave non-essential implementation minutiae (boilerplate, full config schemas, low-level helpers) behind links.
- **Highlight friction and trade-offs.** Explain what makes the problem hard in practice and why the chosen design looks the way it does.
- **Keep code snippets small.** Use brief conceptual snippets (around 10–15 lines at most) only when they clarify an idea better than prose; link to real files instead of pasting full implementations.
- **Stay factually grounded.** Simplifying for humans never means inventing behavior. Every claim about the system must match the actual codebase and technical documentation.

---

## Proposals and Commits

An article must not link to a proposal. This covers `docs/proposals/` and `docs/proposals/done/`.
A proposal is temporary: Git ignores `docs/proposals/done/`, so a link to an implemented proposal breaks.

- **Carry the information.** If the reader needs a fact, a decision, or a reason from a proposal, write it in the article. Do not replace the explanation with "see the proposal".
- **Cite the commit.** The article may refer to the commit that implemented the logic. Write the short hash in code format, for example `4603513`, so the reader can run `git show` on it.
- **Proposals are source material only.** You may read a proposal to learn the intent. Verify every claim against the code, then state it in the article.

The same rule applies to other documents in `docs/` and to README files. See [STYLE.md](STYLE.md).

---

## Phase 1 — Scope and Grounding

Before drafting, ground the article in reality:

1. **Identify the topic and audience.** Confirm what system element, concept, or problem the article covers, who will read it, and what language to write it in.
2. **Explore the codebase and technical docs.** Read relevant files in `docs/` (`docs/ARCHITECTURE.md`, `docs/proposals/`, `docs/proposals/done/`) and the actual source code, configurations, and tests. Treat proposals as source material: copy the needed facts into the article and do not link to them. Find the implementing commits with `git log` and cite them by hash.
3. **Trace the real mechanism.** Verify how the feature or subsystem works today—not how an outdated doc or guess suggests it works.
4. **Clarify only what the codebase cannot answer.** If the focus, target audience, or destination path within `docs/` is ambiguous, ask the user concisely before drafting.

---

## Phase 2 — Distill the Core Narrative

Separate the **big picture** from the **implementation details** before writing prose:

1. **Frame the problem:** What problem does this part of the system solve, and what breaks or gets messy without it?
2. **Extract the core principle:** How does the solution work at a high level? Reduce it to 2–4 key ideas or moving parts a reader can hold in their head at once.
3. **Identify the main difficulties:** What are the real engineering challenges, edge cases, or trade-offs involved (for example, state synchronization, static build constraints, failure modes, or tooling friction)?
4. **Decide what to leave out:** List implementation details that distract from the main idea (exact schema fields, full routing matrices, CLI flags, helper internals) and map each to the technical doc or source file that covers it.

---

## Phase 3 — Draft the Article

Write the article to `docs/articles/<slug>.md` (or `docs/<slug>.md`) using the structure below.

### Article Structure

Adapt headings naturally to fit the topic and language, while covering these five beats:

1. **Title & Opening Summary**
   - A clear title and 1–2 short paragraphs stating what this topic is, why it matters, and what the reader will learn.
2. **The Problem & Context**
   - What challenge the system faced and the constraints involved.
3. **How It Works in Principle**
   - A plain-language walkthrough of the architecture or mechanism.
   - Add a small conceptual diagram (`flowchart` or `sequenceDiagram`) when a visual flow explains interactions faster than paragraphs.
   - Keep details high enough that a reader understands the design without reading code line by line.
4. **Main Difficulties & Trade-offs**
   - The key problems that arise in practice, what constraints force the current design, and what compromises were made.
5. **Where to Look Next (References)**
   - Direct links to authoritative technical documents (architecture docs, specs) and key source files, each with a one-line note on what details live there. Do not link to proposals. Cite implementing commits by hash instead.

### Template Skeleton

```markdown
# <Clear, Human-Readable Title>

<1–2 short paragraphs introducing the topic, what problem it solves, and the core idea.>

## Why This Matters / The Problem

<Explain the problem and constraints in plain language. Avoid jumping straight into file paths or config syntax.>

## How It Works in Principle

<Walk through the core mechanism at a conceptual level. Focus on how the main pieces fit together and why.>

<!-- Optional: include a compact Mermaid diagram if it clarifies the flow. -->

## Key Challenges and Trade-offs

- **<Challenge 1>:** <What makes this hard and how the system handles it.>
- **<Challenge 2>:** <What trade-off exists and what it costs or buys.>

## Further Reading & Implementation Details

- **Technical specification:** [<doc-name>](<relative-path-to-doc>) — <what details it specifies>
- **Core implementation:** [`<file-or-module>`](<relative-path-to-source>) — <what part of the mechanism lives here>
- **History:** `<short-hash>` — <what the commit implemented>
```

---

## Phase 4 — Readability and Accuracy Review

Before finishing, verify the article against both the reader's needs and the codebase:

- [ ] **Clear mental model:** A human unfamiliar with this area can explain *what* the system does, *how* it works in principle, and *why* it is hard after one read.
- [ ] **No spec bloat:** Non-essential implementation details, full schemas, and long code dumps are omitted and delegated to links.
- [ ] **Human-friendly prose:** Formulations are natural, clear, and free of stiff specification phrasing.
- [ ] **Factually accurate:** Every statement about architecture, behavior, and constraints matches the actual repository.
- [ ] **Valid references:** Every linked technical document and source path exists and points to the right place.
- [ ] **No proposal links:** The article links to no file in `docs/proposals/`. Needed facts are stated in the article, and implementing commits are cited by hash. Each cited hash resolves with `git show`.
- [ ] **Correct location:** The file lives inside `docs/` (`docs/articles/<slug>.md` or `docs/<slug>.md`).

---

## Anti-Patterns

- **Specification in disguise:** Copying a proposal or `ARCHITECTURE.md` section with every field name, API signature, and edge-case rule.
- **Missing the "why" and difficulties:** Describing only the happy path or listing files without explaining the underlying problem and friction points.
- **No trail to the details:** Writing a high-level essay with no links to the technical docs or source code where an engineer can verify specifics.
- **Unverified assumptions:** Describing how something *probably* works instead of checking the real codebase and docs first.
- **Link to a proposal:** Pointing the reader to `docs/proposals/` (or `done/`) instead of stating the needed facts. The link breaks when the proposal moves or is deleted.
- **Code wall:** Pasting large source blocks when a two-sentence conceptual explanation and a file link communicate better.
