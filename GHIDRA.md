# Closed-Source Binary Investigation Guide (Ghidra MCP)

## Goal
Investigate closed-source binaries and SDK libraries through the headless Ghidra MCP server.
Identify initialization parameters, struct layouts, and internal control flow.
Persist all findings into the Ghidra project and produce readable C/header exports and Markdown reports for human review.

## Operating Model
* The agent owns all direct interaction with Ghidra through MCP tools.
* The user reviews Markdown reports and exported `.c` / `.h` files.
* The agent applies every user-requested rename, type correction, or comment directly in Ghidra and regenerates exports.
* Bind all findings to a specific library version and SHA256 digest.

## Prerequisites & Environment
The headless Ghidra MCP backend is managed by `agentic/tools/ghidra/ghidra-mcp.py` using a project-root manifest (`.ghidra.json`).
The backend mounts the host project root read-only at `/workspace/repo` and starts without pre-importing binaries.

1. Initialize `.ghidra.json` once in the host project root:
   ```bash
   python3 agentic/tools/ghidra/ghidra-mcp.py init --project-name <project>
   ```
2. Start the persistent Streamable HTTP backend:
   ```bash
   python3 agentic/tools/ghidra/ghidra-mcp.py up
   ```
3. Connect detected `agy` and Claude Code clients (and register `agentic/skills`):
   ```bash
   python3 agentic/tools/ghidra/ghidra-mcp.py connect --link-skills
   ```
4. Import binaries and SDK C headers incrementally, only when needed:
   * **On-demand via MCP (no restart):** call `import_binary` on `/workspace/repo/<relative/path/to/lib.so>`.
   * **On-demand via CLI (SHA256-tracked, idempotent):**
     ```bash
     python3 agentic/tools/ghidra/ghidra-mcp.py import-binary <path/to/libfoo.so>
     python3 agentic/tools/ghidra/ghidra-mcp.py import-headers --program libfoo.so <path/to/include>
     ```

If a required MCP tool (such as rename, comment, or data-type tools) is not visible, load its tool group first or verify server connectivity with `ghidra-mcp.py status`.

## Investigation Protocol

### Phase 0: Bootstrap & Backend Readiness
Before running any Ghidra MCP tool, verify the project manifest and backend state from the host project root:
1. Check whether `.ghidra.json` exists in the project root.
   If missing, create it:
   ```bash
   python3 agentic/tools/ghidra/ghidra-mcp.py init
   ```
2. Check whether the Ghidra MCP backend is running:
   ```bash
   python3 agentic/tools/ghidra/ghidra-mcp.py status
   ```
3. If the container is not running or the endpoint is not reachable, start it:
   ```bash
   python3 agentic/tools/ghidra/ghidra-mcp.py up
   ```
4. Verify that Ghidra MCP tools are visible in the current session.
   If the MCP server is not registered in the client config yet, run `python3 agentic/tools/ghidra/ghidra-mcp.py connect --link-skills` and inform the user if a client reload is required to pick up the new MCP server.

### Phase 1: Context, Cache & Incremental Import Check
Before querying Ghidra, check existing project knowledge and loaded binaries:
1. Read existing notes in `docs/re-notes/` for the target library version.
2. Read `<exports-dir>/INDEX.md` if present.
3. Verify the target binary version or SHA256 digest matches the active Ghidra project.
4. Answer directly from verified notes if the question is already documented.
5. Check loaded binaries via MCP (`list_project_binaries`). If the target binary is not yet imported, import only that binary incrementally via MCP (`import_binary("/workspace/repo/...")`) or `ghidra-mcp.py import-binary <path>`.
6. If public SDK `.h` headers exist and are not yet loaded for that program, import them via `ghidra-mcp.py import-headers --program <name> <headers-dir>`.

### Phase 2: Anchor Identification
Start from a concrete anchor instead of browsing functions at random:
1. Search exported symbols for the relevant public API entrypoint (for example, `*_init`, `*_set_param`, `*_process_packet`).
2. Search strings for error messages, log tags, or protocol identifiers.
3. Locate relevant SDK struct types or enum values imported from public headers.

### Phase 3: Hypothesis-Driven Traversal
Follow only the execution path relevant to the user question:
1. Decompile the anchor function.
2. Trace incoming and outgoing XREFs along the target data or control path.
3. Inspect struct field offsets and compare them against public SDK headers.
4. Read static dispatch tables in `.rodata` by index instead of decompiling every handler.
5. Limit context usage: inspect one function at a time and paginate large XREF lists.
6. Stop after 2 dead ends on a hypothesis; report the findings and ask the user before widening scope.

### Phase 4: Persist Findings & Export Readable Views
Record every verified discovery so knowledge accumulates across sessions:
1. Rename verified internal functions and key local variables in Ghidra via MCP.
2. Add a concise `plate` comment on each analyzed function summarizing its purpose and key conditions.
3. Add `eol` comments on non-obvious struct offsets, magic constants, or feature flags.
4. Export readable `.c` files and `types.h` for human review:
   ```bash
   python3 agentic/tools/ghidra/ghidra-mcp.py export \
     --functions <fn1> <fn2> \
     --types <struct1> <enum1>
   ```
   Use `--annotated-only` to export all agent-annotated functions in the project.

### Phase 5: Report & Dynamic Verification
1. Save or update the library note in `docs/re-notes/<lib>-<version>.md`.
2. State the exact root cause, affected configuration fields, and default values.
3. Link every claim to function names, hex addresses, and exported `.c` / `types.h` files.
4. Propose a concrete dynamic check (minimal test case, sample `.pcap` run, or debugger breakpoint) to confirm the static finding at runtime.

## Human-in-the-Loop Correction Cycle
When the user reviews an exported `.c` file, `types.h`, or report and requests corrections:
1. Apply the requested renames, comments, or data-type updates in Ghidra via MCP.
2. Re-run `ghidra-mcp.py export` to refresh the readable files.
3. Update `docs/re-notes/<lib>-<version>.md` with the revised conclusions.

## Report Template (`docs/re-notes/<lib>-<version>.md`)

```markdown
<!-- Updated: YYYY-MM-DD | Binary: <filename> | SHA256: <sha256> -->

# <Library Name> (<Version>) — Investigation Notes

## Question
State the exact behavior, parameter, or anomaly under investigation.

## Findings
- **Entrypoint:** `<symbol>` (`0x<addr>`)
- **Relevant Config / Struct Fields:** `<struct_name>.<field>` (`+0x<offset>`)
- **Observed Logic:** Concise explanation of the decision path.

## Control Flow
\`\`\`mermaid
flowchart TD
    A["entrypoint (0x...)"] --> B{"check cfg->flag (+0x...)"}
    B -- "0" --> C["fallback path"]
    B -- "1" --> D["target path"]
\`\`\`

## Exported Artifacts
- Functions: [INDEX.md](../re-exports/INDEX.md)
- Types: [types.h](../re-exports/types.h)

## Recommended Change & Dynamic Verification
1. Configuration change to test.
2. Exact test command, `.pcap` input, or debugger check to verify runtime behavior.
```

## Completion Criteria
The investigation is complete when all items are checked:
- [ ] `.ghidra.json` exists and the Ghidra MCP backend is verified running.
- [ ] Existing notes and exports checked before querying Ghidra.
- [ ] Target binary version or SHA256 recorded.
- [ ] Verified functions, variables, and comments persisted in Ghidra via MCP.
- [ ] Readable `.c` functions and `types.h` struct layouts exported for user review.
- [ ] Report written with exact addresses, struct offsets, and a dynamic verification step.
