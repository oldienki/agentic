# Go Architecture Analysis Specifics

## 1. Module, Package Layout, and Visibility
* Analyze `go.mod` and `go.work`: identify the Go toolchain version, workspace modules, `replace` directives, and direct vs indirect dependencies.
* Map directory layering: `cmd/<bin>` entry points, `internal/` private domain/infrastructure packages (compiler-enforced visibility boundary), and exported `pkg/` or root library packages.
* Keep package boundaries acyclic and cohesive. Flag `init()` functions that perform I/O, mutate globals, or register implicit behavior.

## 2. Interfaces, Generics, and Domain Modeling
* Follow consumer-defined small interfaces ("accept interfaces, return structs"). Flag fat producer-side interfaces that couple unrelated behaviors.
* Identify domain types: typed IDs, enums (`iota` + validation), zero-value usability, functional options, and generic helpers (`[T any]` / constrained type parameters).
* Separate exported wire/DTO structs from internal domain structs where API compatibility matters.

## 3. Concurrency, Goroutines, and Context Propagation
* Verify `context.Context` is the first parameter on every blocking, I/O, or cancellable operation and is never stored inside structs.
* Map goroutine ownership and lifecycle: every spawned goroutine must have a documented owner and deterministic shutdown path (`errgroup.Group`, `sync.WaitGroup`, `ctx.Done()`).
* Trace channel ownership (who closes the channel), buffer sizing / backpressure, and shared-state guards (`sync.Mutex`, `sync.RWMutex`, `sync/atomic`). Confirm mutexes are never copied by value.

## 4. Error Handling and Sentinel Boundaries
* Trace error wrapping (`fmt.Errorf("...: %w", err)`), sentinel errors (`errors.Is`), and typed errors (`errors.As`).
* Check boundary translation: internal storage/driver errors must not leak unabstracted across public package boundaries unless documented.
* Confirm `panic` is reserved for programmer invariants or unrecoverable startup failures and never crosses public API boundaries (except explicit HTTP/RPC recovery middleware).

## 5. I/O, Networking, and Resource Lifecycles
* Verify explicit timeouts on every `http.Server` (`ReadHeaderTimeout`, `ReadTimeout`, `WriteTimeout`, `IdleTimeout`), `http.Client`, `net.Dialer`, and `exec.CommandContext`. Never rely on `http.DefaultClient` or `http.DefaultServeMux` in production services.
* Trace `defer` cleanup for files, `http.Response.Body` (drain + close for keep-alive reuse), `sql.Rows`, `time.Ticker`, and `context.CancelFunc`. Flag `defer` inside loops.
* Audit `os/exec` invocations for argument lists (no shell interpolation), stderr capture, and process-group cleanup on cancellation.

## 6. Serialization, Storage, and Transactions
* Map `encoding/json`, Protobuf, or binary framing boundaries; check `DisallowUnknownFields`, integer/size limits (`http.MaxBytesReader`), and schema versioning.
* Trace `database/sql` / `pgx` pools (`SetMaxOpenConns`, `SetMaxIdleConns`, `SetConnMaxLifetime`), explicit transaction scoping (`Tx` rollback on error), and migration tooling.

## 7. CGO, Unsafe, and Build Constraints
* Catalog `//go:build` constraints, platform-specific `_linux.go`/`_windows.go` files, `import "C"` (CGO) boundaries, and `unsafe.Pointer` / `reflect` usage.
* Document CGO pointer passing rules, memory ownership across C/Go boundaries, and cross-compilation impact (`CGO_ENABLED=0`).

## 8. Performance, Memory, and Escape Analysis
* Identify hot-path allocations, slice pre-allocation (`make([]T, 0, n)`), `strings.Builder` / `bytes.Buffer`, `sync.Pool` lifecycles, and unnecessary interface boxing.
* Check slice sub-slicing retention (retaining large backing arrays via small sub-slices).

## 9. Observability and Telemetry
* Document structured logging (`log/slog`, `zap`, `zerolog`), OpenTelemetry tracing/metrics propagation via `context.Context`, and health/readiness endpoints.

## 10. Test Organization
* Identify table-driven unit tests (`*_test.go`, `t.Helper()`, `t.Parallel()`), black-box package tests (`package foo_test`), race-detector coverage (`go test -race`), fuzz tests (`func Fuzz*`), and benchmarks (`func Benchmark*`).
* Note test isolation (`t.TempDir()`, `httptest.Server`, injected interfaces/clocks).

## 11. Analysis Tools
* `go vet ./...` & `golangci-lint run ./...` — Static analysis and architecture linting.
* `go test -race ./...` — Concurrency race detection.
* `go test -bench=. -benchmem ./...` & `go tool pprof` — Allocation and CPU profiling.
* `go build -gcflags=-m ./...` — Compiler escape analysis and inlining diagnostics.
* `govulncheck ./...` — Known vulnerability scanning across the call graph.
* `go mod graph` / `go mod why` — Module dependency topology audit.
