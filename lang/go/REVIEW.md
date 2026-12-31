# Go Code Review Supplement

> **Note:** Read [REVIEW.md](../../REVIEW.md) first for the 3-stage workflow, report templates, metadata headers, severity escalation rules, parallel mode ([REVIEW_AGENTS.md](../../REVIEW_AGENTS.md)), and Phase 5 integration.

## Baseline Assumptions

- The target code already passes `gofmt`, `go vet ./...`, `golangci-lint run ./...`, and `go test -race ./...` (or overrides in `docs/NOTES.md`).
- Focus on goroutine/context safety, error and resource reliability, allocation discipline, and Go package architecture.

## Multi-Language Boundary Note

When Go invokes external processes (`os/exec.CommandContext`) or crosses a CGO boundary (`import "C"`), add a task for `[Role: Error & Resource Reliability Expert]` or `[Role: Principal Go Architect]` covering argument safety, process cleanup, C memory ownership, and cross-compilation impact.

## Stage 1: Role Trigger Table

| Diff Trigger / Modifiers | Assigned Role | Role Guideline File |
| :--- | :--- | :--- |
| `go func`, `chan`, `select`, `sync.Mutex`, `sync.RWMutex`, `sync.WaitGroup`, `errgroup`, `sync/atomic`, `context.Context`, `time.Timer`/`Ticker` | `[Role: Concurrency & Context Expert]` | `agentic/lang/go/review_roles/concurrency.md` |
| `error`, `fmt.Errorf`, `errors.Is`/`As`, `defer`, `Close()`, `http.Client`/`Server`, `net.Dialer`, `sql.Rows`/`Tx`, `os/exec`, `panic`/`recover`, retries | `[Role: Error & Resource Reliability Expert]` | `agentic/lang/go/review_roles/reliability.md` |
| Hot loops, `make`/`append`, `strings.Builder`, `bytes.Buffer`, `sync.Pool`, sub-slicing, `reflect`, `encoding/json` streaming, `unsafe.Pointer`, `Benchmark*` | `[Role: Performance & Allocation Expert]` | `agentic/lang/go/review_roles/performance.md` |
| New packages, `internal/` boundaries, exported interfaces/structs, `go.mod`, `init()`, global mutable state, `import "C"`, `//go:build`, CLI flags | `[Role: Principal Go Architect]` | `agentic/lang/go/review_roles/architecture.md` |

### Example `REVIEW_PLAN.md`

```markdown
# Review Plan

- [ ] **[Role: Concurrency & Context Expert]** Audit worker goroutine shutdown and mutex locking in `internal/queue/worker.go`
- [ ] **[Role: Error & Resource Reliability Expert]** Check HTTP client timeouts and response body closing in `internal/client/api.go`
- [ ] **[Role: Performance & Allocation Expert]** Check buffer reuse and slice pre-allocation in `internal/codec/frame.go`
- [ ] **[Role: Principal Go Architect]** Evaluate exported interface surface and package boundaries in `pkg/store/store.go`
```

## Stage 2: Role File Map (Step 2.1)

- `[Role: Concurrency & Context Expert]` → `agentic/lang/go/review_roles/concurrency.md`
- `[Role: Error & Resource Reliability Expert]` → `agentic/lang/go/review_roles/reliability.md`
- `[Role: Performance & Allocation Expert]` → `agentic/lang/go/review_roles/performance.md`
- `[Role: Principal Go Architect]` → `agentic/lang/go/review_roles/architecture.md`

## Optional Verification (Step 2.4)

- Concurrency findings: `go test -race -count=20 ./<pkg>/...` on affected packages.
- Performance findings: `go test -bench=. -benchmem ./<pkg>/...` and `go build -gcflags=-m ./<pkg>/...` for escape analysis.
- Dependency/security findings: `govulncheck ./...` when installed.
