# STYLE.md

This document defines the Writing Style Standard for this project.
Plans, reviews, and documentation produced under [WORKFLOW.md](WORKFLOW.md) must follow these ASD-STE100-inspired rules.
Technical nomenclature (crate names, type names, function names, tool names) is exempt.

- Use active voice. Do not use passive voice.
- Write one instruction or one idea per sentence.
- Keep sentences short. Do not exceed 25 words per sentence.
- Prefer present tense.
- Use one term per concept. Do not alternate between synonyms for the same thing (e.g., always "task," never "step" or "item" for the same concept).
- Avoid vague qualifiers (e.g., "several," "some," "various"). State exact counts or conditions when known.
- Do not use Mermaid `C4*` diagrams (`C4Context`, `C4Container`, etc.) because they render unreadably. Use `flowchart` or `graph` syntax instead.

## References in Documentation

These rules apply to documents in `docs/` and to README files.
They do not apply to proposals and plans. A plan must reference its proposal (see [PROPOSAL.md](PROPOSAL.md)).

- Do not link to a proposal from documentation. This covers `docs/proposals/` and `docs/proposals/done/`.
- A proposal is temporary. Implementation moves it to `docs/proposals/done/` with a new file name, so a link to it breaks. A project may also exclude `docs/proposals/done/` from Git (see [PROPOSAL.md](PROPOSAL.md), Archive Policy).
- Write the information that the reader needs from a proposal in the document itself.
- Do not write "see the proposal" in place of an explanation.
- Refer to the commit that implemented the logic. Write the short hash in code format, for example `4603513`.
