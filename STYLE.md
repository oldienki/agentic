# STYLE.md

This document defines the Writing Style Standard for AI-facing documentation, plans, proposals, sketches, and reviews produced under `agentic/`.
Technical nomenclature (crate names, type names, function names, tool names) is exempt.

## Hard Rules

These rules are mandatory and enforced by `agentic-lint.py` or review gates:

- Do not use Mermaid `C4*` diagrams (`C4Context`, `C4Container`, etc.) because they render unreadably. Use `flowchart`, `graph`, `sequenceDiagram`, `stateDiagram-v2`, or `classDiagram` syntax instead.
- Follow the References in Documentation rules below (zero links from `docs/` or `README.md` to `docs/proposals/`).

## Style Guidelines

Follow these ASD-STE100-inspired guidelines to keep technical documents clear and unambiguous without sacrificing technical precision:

- Use active voice. Avoid passive voice.
- Express one instruction or one core idea per sentence.
- Keep sentences concise (target at most 25 words per sentence when clarity allows).
- Prefer present tense.
- Use one term per concept. Do not alternate between synonyms for the same concept (for example, always "task", not "step" or "item" interchangeably).
- Avoid vague qualifiers ("several", "some", "various"). State exact counts or conditions when known.

## References in Documentation

These rules apply to documents in `docs/` and to README files.
They do not apply to proposals and plans. A plan must reference its proposal (see [PROPOSAL.md](PROPOSAL.md)).

- Do not link to a proposal from documentation. This covers `docs/proposals/` and `docs/proposals/done/`.
- A proposal is temporary. Implementation moves it to `docs/proposals/done/` with a new file name, so a link to it breaks. A project may also exclude `docs/proposals/done/` from Git (see [PROPOSAL.md](PROPOSAL.md), Archive Policy).
- Write the information that the reader needs from a proposal in the document itself.
- Do not write "see the proposal" in place of an explanation.
- Refer to the commit that implemented the logic. Write the short hash in code format, for example `4603513`.
