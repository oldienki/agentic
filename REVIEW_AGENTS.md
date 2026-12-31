# REVIEW_AGENTS.md — Parallel Role Agents for Code Review

This document defines an optional execution mode for Stage 2 of [REVIEW.md](REVIEW.md) and its language supplements (`lang/<lang>/REVIEW.md`).
In this mode, one sub-agent per role reviews the code in a fresh context, in parallel.
Stages 1 and 3 do not change. The default mode stays sequential.

> **Note:** All review documents produced under this mode follow [STYLE.md](STYLE.md).

## Why

A sequential review runs every role in one context.
Later roles see earlier findings and tend to confirm them instead of looking with their own lens.
A separate agent per role sees only its role file and its code regions, so its judgment stays independent.
Parallel agents also shorten the review of large diffs.

The cost is higher token use, and findings that come back without the reasoning behind them.
The orchestrator therefore verifies every blocking finding before Stage 3.

## When to Use

Use the mode only when all of these conditions hold:
- The agent client can start sub-agents (for example, the Agent tool in Claude Code). Without that capability, run Stage 2 sequentially.
- The user asked for it, or the user approved it after the orchestrator proposed it.

Propose the mode, with the planned number of agents, when Stage 1 produces at least 3 roles or the diff exceeds 20 files.
Never start sub-agents without the user's approval.

## Roles in This Mode

- **Orchestrator:** The main agent. It runs Stage 1, starts the role agents, merges and verifies their findings, and runs Stage 3.
- **Role agent:** A sub-agent that executes all `REVIEW_PLAN.md` tasks of one role. It only reads code and writes one findings file.

Start one role agent per role in `REVIEW_PLAN.md`, not one per task.
Start all role agents at the same time when the client allows it.

## Orchestrator Procedure

1. **Stage 1 as usual:** Write `REVIEW_PLAN.md` in `project/reviews/<review_name>/`. Group its tasks by role.
2. **Brief each role agent** with the Role Agent Brief below. Give each agent only:
   - its role file path and its tasks from `REVIEW_PLAN.md`;
   - the review range and the code regions of its tasks;
   - the paths of `docs/NOTES.md`, `agentic/REVIEW.md`, the language `lang/<lang>/REVIEW.md`, and its output file.
   Do not pass your own hypotheses, suspected defects, or other roles' findings. An agent that receives a hypothesis tends to confirm it.
3. **Wait for every agent.** Do not review the same tasks yourself while the agents run.
4. **Handle failures:** If an agent fails or returns no findings file, start it once more with the same brief. If it fails again, execute that role's tasks sequentially yourself and record the fallback.
5. **Merge:** Concatenate the role findings files into `INTERMEDIATE_REVIEW.md` in `REVIEW_PLAN.md` order. Mark every task `[x]` in `REVIEW_PLAN.md`.
6. **Verify blocking findings:** For every `CRITICAL` finding, and every `WARNING` that the escalation rules could raise to `CRITICAL`, open the cited code and confirm the defect yourself.
   - Mark each one `confirmed` or `refuted` with one line of evidence in `INTERMEDIATE_REVIEW.md`.
   - Drop `refuted` findings from Stage 3, but keep them in `INTERMEDIATE_REVIEW.md`.
7. **Stage 3 as usual:** Deduplicate, escalate, and write `FINAL_REVIEW.md`. Add `<!-- Mode: parallel (<N> role agents, <M> fallbacks) -->` to the metadata header of both review files.

## Role Agent Brief

Fill in the placeholders and send this text as the agent's complete task:

```markdown
You are the <Role Name> in a role-based code review. Work alone; other roles review other aspects.

Read first:
1. <path to role file> — adopt its persona, checklist, anti-patterns, best practices, and severity criteria.
2. agentic/REVIEW.md and <path to lang/<lang>/REVIEW.md> — Stage 2 rules, findings template, and safe Step 2.4 checks.
3. docs/NOTES.md (if present) — project constraints your role must enforce.

Review range: <base_commit>..<head_commit>
Your tasks (from REVIEW_PLAN.md):
- <task 1: file and region>
- <task 2: file and region>

Rules:
- Inspect only through your role. Read any file you need for context.
- Do not edit, create, or delete project files, except your output file. Do not commit, push, or change Git state.
- You may run read-only commands (git log/diff/show, grep) and the cheap, safe verification steps that REVIEW.md Step 2.4 allows. Never run anything against real hardware, external services, or the user's system.
- Do not report formatting or lints that the project's tools already enforce.
- Cite every finding as path:line with a concrete risk and a concrete fix. State what you verified and what you only suspect.

Output:
- Write your findings to <project/reviews/<review_name>/roles/<role_slug>.md> using the REVIEW.md Step 2.2 template, one section per task.
- Reply with the number of findings per severity and the output path. Do not repeat the findings in the reply.
```

## Artifact Layout

```text
project/reviews/<review_name>/
├── REVIEW_PLAN.md
├── roles/
│   ├── <role_slug>.md        ← one file per role agent
│   └── ...
├── INTERMEDIATE_REVIEW.md    ← merged role files plus confirmed/refuted marks
└── FINAL_REVIEW.md
```

## Completion Criteria

- [ ] The user approved the parallel mode before any sub-agent started.
- [ ] Each role agent received only its role, tasks, range, and paths, without the orchestrator's hypotheses.
- [ ] Every role has a findings file, or a recorded sequential fallback.
- [ ] Every `CRITICAL` finding is marked `confirmed` or `refuted` with evidence.
- [ ] Both review files record the mode in their metadata header.
