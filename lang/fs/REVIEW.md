# F#/.NET Code Review Supplement

> **Note:** Read [REVIEW.md](../../REVIEW.md) first for the 3-stage workflow, report templates, metadata headers, severity escalation rules, parallel mode ([REVIEW_AGENTS.md](../../REVIEW_AGENTS.md)), and Phase 5 integration.

## Baseline Assumptions

- The target code already passes `dotnet build --warnaserror`, `fantomas`, and `fsharplint` (or overrides in `docs/NOTES.md`).
- Focus on type-driven design, async/task correctness, interop safety, allocation discipline, and architecture.

## Multi-Language Boundary Note

When F# invokes native libraries (P/Invoke, `LibraryImport`) or exposes APIs to C#, add a task for `[Role: Interop & Unsafe Expert]` or `[Role: Principal Type-Driven Architect]` covering pinning lifetimes, marshaling, and binary/consumer compatibility.

## Stage 1: Role Trigger Table

| Diff Trigger / Modifiers | Assigned Role | Role Guideline File |
| :--- | :--- | :--- |
| `NativePtr`, `fixed`, `[<DllImport>]`, `Marshal`, `GCHandle`, `SafeHandle`, `unmanaged`, `nativeint`, `void*` | `[Role: Interop & Unsafe Expert]` | `agentic/lang/fs/review_roles/interop.md` |
| `async`/`task` CEs, `MailboxProcessor`, `lock`, `Monitor`, `Interlocked`, `SemaphoreSlim`, `Channel`, `CancellationToken` | `[Role: Concurrency Expert]` | `agentic/lang/fs/review_roles/concurrency.md` |
| Discriminated unions, records, `.fsi` signature files, modules, interfaces, `Result`/`Option` error modeling, public APIs | `[Role: Principal Type-Driven Architect]` | `agentic/lang/fs/review_roles/architecture.md` |
| `Span`/`Memory`, `[<Struct>]`, `byref`/`inref`, `voption`, recursion depth, `seq`/`List`/`Array` in hot paths, boxing | `[Role: Performance & Allocation Expert]` | `agentic/lang/fs/review_roles/performance.md` |
| `async`/`task` + `IDisposable`/interop in same scope, `Async.AwaitTask`/`StartAsTask`/`StartImmediate`, `SynchronizationContext`, locks composed with agents | `[Role: Cross-Cutting Integration Expert]` | `agentic/lang/fs/review_roles/cross_cutting.md` |

### Example `REVIEW_PLAN.md`

```markdown
# Review Plan

- [ ] **[Role: Interop & Unsafe Expert]** Audit `fixed` pinning and `NativePtr` lifetime in `src/io/native_buffer.fs`
- [ ] **[Role: Concurrency Expert]** Check cancellation propagation and `SemaphoreSlim` usage in `src/net/worker.fs`
- [ ] **[Role: Principal Type-Driven Architect]** Evaluate discriminated-union state modeling in `src/domain/connection.fs`
- [ ] **[Role: Performance & Allocation Expert]** Verify tail recursion and `voption` usage in `src/parsing/scanner.fs`
- [ ] **[Role: Cross-Cutting Integration Expert]** Audit `IDisposable` lifetime across `let!` points in `src/net/channel.fs`
```

## Stage 2: Role File Map (Step 2.1)

- `[Role: Interop & Unsafe Expert]` → `agentic/lang/fs/review_roles/interop.md`
- `[Role: Concurrency Expert]` → `agentic/lang/fs/review_roles/concurrency.md`
- `[Role: Principal Type-Driven Architect]` → `agentic/lang/fs/review_roles/architecture.md`
- `[Role: Performance & Allocation Expert]` → `agentic/lang/fs/review_roles/performance.md`
- `[Role: Cross-Cutting Integration Expert]` → `agentic/lang/fs/review_roles/cross_cutting.md`

## Optional Verification (Step 2.4)

- Concurrency findings: `dotnet test -c Release` and repeated runs of affected test modules.
- Interop findings: `dotnet test` under stress or alternative GC settings (`DOTNET_GCHeapHardLimit` / Server GC) to expose pinning and finalization hazards.
- Performance findings: `BenchmarkDotNet` micro-benchmarks and `dotnet-counters`/`dotnet-trace` for allocation and contention evidence.
