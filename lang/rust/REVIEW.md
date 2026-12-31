# Rust Code Review Supplement

> **Note:** Read [REVIEW.md](../../REVIEW.md) first for the 3-stage workflow, report templates, metadata headers, severity escalation rules, parallel mode ([REVIEW_AGENTS.md](../../REVIEW_AGENTS.md)), and Phase 5 integration.

## Baseline Assumptions

- The target code already passes `cargo clippy -- -D warnings` and `rustfmt` (or overrides in `docs/NOTES.md`).
- Focus on memory safety, unsoundness, concurrency hazards, embedded hardware constraints, and architecture.

## Multi-Language Boundary Note

When Rust exposes or consumes an FFI boundary (C/C++ libraries, Python bindings, or invoked shell commands), add a task for `[Role: Unsafe Soundness Expert]` or `[Role: Principal Systems Architect]` covering ABI layout, ownership transfer, and panic safety across the boundary.

## Stage 1: Role Trigger Table

| Diff Trigger / Modifiers | Assigned Role | Role Guideline File |
| :--- | :--- | :--- |
| `unsafe`, raw pointers (`*const`, `*mut`), `transmute` | `[Role: Unsafe Soundness Expert]` | `agentic/lang/rust/review_roles/unsafe_expert.md` |
| `Atomic*`, `Mutex`, `RwLock`, `async` / `tokio` | `[Role: Concurrency Expert]` | `agentic/lang/rust/review_roles/concurrency.md` |
| Traits, public APIs, Type-State pattern, layering | `[Role: Principal Systems Architect]` | `agentic/lang/rust/review_roles/architecture.md` |
| `no_std`, `volatile`, MMIO, `#[interrupt]`, DMA, `cortex_m`, PAC | `[Role: Embedded Baremetal Expert]` | `agentic/lang/rust/review_roles/embedded.md` |
| `unsafe` + `async` in same scope, manual `Send`/`Sync` impl, raw pointers in async types, lock-free across sync/async | `[Role: Cross-Cutting Integration Expert]` | `agentic/lang/rust/review_roles/cross_cutting.md` |

### Example `REVIEW_PLAN.md`

```markdown
# Review Plan

- [ ] **[Role: Unsafe Soundness Expert]** Audit raw pointer casting in `src/ffi/buffer.rs`
- [ ] **[Role: Concurrency Expert]** Check atomic ordering and cancellation safety in `src/net/worker.rs`
- [ ] **[Role: Principal Systems Architect]** Evaluate Type-State pattern ergonomics in `src/connection.rs`
- [ ] **[Role: Embedded Baremetal Expert]** Verify volatile access and ISR synchronization in `src/hal/uart.rs`
- [ ] **[Role: Cross-Cutting Integration Expert]** Audit unsafe+async interaction and Send/Sync correctness in `src/net/raw_channel.rs`
```

## Stage 2: Role File Map (Step 2.1)

- `[Role: Unsafe Soundness Expert]` → `agentic/lang/rust/review_roles/unsafe_expert.md`
- `[Role: Concurrency Expert]` → `agentic/lang/rust/review_roles/concurrency.md`
- `[Role: Principal Systems Architect]` → `agentic/lang/rust/review_roles/architecture.md`
- `[Role: Embedded Baremetal Expert]` → `agentic/lang/rust/review_roles/embedded.md`
- `[Role: Cross-Cutting Integration Expert]` → `agentic/lang/rust/review_roles/cross_cutting.md`

## Optional Verification (Step 2.4)

- `unsafe` findings: `cargo miri test -p <crate_name>` on affected test modules.
- Concurrency findings: `cargo test -p <crate_name> --release` and `loom` tests where available.
- Embedded findings: verify register offsets and bitfields against target PAC docs and hardware reference manuals.
