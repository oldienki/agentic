# tvision-rs notes

Durable facts about the vendored `tvision-rs` crate (`external/tvision-rs`, dependency name `tv`) learned during the Logs-window work (2026-10-25). Verify against the source when unsure — the crate is young and may churn.

## Program and event loop

- `Program::new(backend, clock, theme, desktop_fn, status_fn, menu_fn)` — the three `FnMut(Rect) -> Option<Box<dyn View>>` factories build desktop, status line, menu bar.
- `Program::run_app(|prog, cmd| ...)` takes `FnMut(&mut Program, Command)`. Commands that no view consumed arrive here; dispatch app commands (`Command::custom`) in this callback.
- `Program::exec_view(Box<dyn View>) -> Command` is **top-level only** but is legal inside the `run_app` callback (the pump re-enters `exec_view` there). It runs a blocking modal loop and returns the end command.
- `Program::put_event(ev)` queues an event for the next pump — usable from tests.
- `program.desktop_rect()` gives the desktop bounds (screen minus menu/status rows).

## Modal close semantics

- A plain `Window` does **not** translate Esc into a close. Only `Dialog` converts `Key::Esc` into a posted `Command::CANCEL` (`dialog/dialog.rs` ~line 310). For Esc-to-close modals, use `Dialog`, not `Window`.
- The frame close marker posts `Command::CLOSE`; on a modal window `Window` re-issues it as `Command::CANCEL` (`window.rs` ~line 1530). So `exec_view` returns `Command::CANCEL` for both Esc and close-marker on a `Dialog`.
- `Dialog::new(bounds, title)` defaults: `WindowFlags { move: true, close: true, grow: false, zoom: false }`, gray palette. No buttons are added unless `button_row` is called — a buttonless dialog is fine for a pure viewer.
- `Dialog` embeds a `Window` but does **not** expose `window()`/`standard_scroll_bar`/`client_rect`. Insert a `ScrollBar` manually at the right edge via `insert_child` (the `filedlg.rs` pattern): `ScrollBar::new(Rect::new(width-2, 1, width-1, height-1))` for a vertical bar inside the bordered frame; place content at `Rect::new(1, 1, width-2, height-1)` (window-local coords).

## Scroller (scrollable text views)

- `Scroller::new(bounds, h_scroll_bar: Option<ViewId>, v_scroll_bar: Option<ViewId>)` — takes the **ViewIds** of sibling scroll bars minted beforehand (`window.standard_scroll_bar(ScrollBarOptions{vertical:true, ..})` on `Window`, or manual `insert_child` on `Dialog`).
- `set_limit(x, y, ctx)` publishes content extent to the bars via deferred pump ops. `scroll_to(x, y, ctx)` requests a position (bars clamp it; the `SCROLL_BAR_CHANGED` broadcast → `apply_delta` updates `delta`).
- `delta` is the public read field: screen row `y` renders logical row `delta.y + y`. `limit()` returns the stored extent.
- `Scroller` base `handle_event` only reacts to scrollbar broadcasts — keyboard/wheel scrolling must be handled by the owning widget (`Key::Up/Down/Left/Right/PageUp/PageDown/Home/End`, `Event::MouseWheel` with `MouseWheel::Up/Down`).
- **`Context` is unavailable in constructors.** Any `set_limit`/`scroll_to` setup must run lazily — e.g. an `initialized` flag checked at the top of `handle_event`. (The `Terminal` widget documents the same constraint via its `init()`.)
- Consume an event inside a handler with `ev.clear()` (sets `Event::Nothing`), not an `Event::Cleared` variant (does not exist).
- `#[tv::delegate(to = field)]` on `impl View for T` forwards all `View` methods to the embedded field (state, bounds, focus) — override only `draw`/`handle_event`.

## Menus, commands, status line

- `Command::custom("name")` mints app commands; all commands are enabled by default.
- Menu: `Menu::builder().submenu("~F~ile", key, |m| m.command_key("~L~ogs", cmd, key_event, "Alt-L"))`. `Menu.items` and `MenuItem::{Command,SubMenu}` fields are public — inspectable in tests without a live view.
- Accelerator lookup for tests: `tv::menu::menu_view::hot_key(&menu, key_event) -> Option<Command>` (recurses into submenus, skips separators and disabled items). **Do not confuse** with `tv::hot_key(&str) -> Option<char>` at the crate root — that one parses the `~x~` tilde marker in labels.
- Status line: `StatusDef::list().def_all(|d| d.item("~Alt-L~ Logs", key_event, cmd)).build()` → `Vec<StatusDef>`; `StatusItem { text, key_code, command }` fields are public. Extract the defs builder into a private helper so unit tests can assert bindings.

## Headless testing

- `HeadlessBackend::new(w, h) -> (HeadlessBackend, HeadlessHandle)`; move the backend into `Program::new`, keep the handle.
- `handle.push_key(Key::Esc, KeyModifiers::default())`, `handle.push_event(ev)`, `handle.snapshot() -> String` (golden screen text+attrs), `handle.buffer()`, `handle.resize(w, h)`.
- `tv::timer::ManualClock::new(0)` is the deterministic clock; `tv::Theme::default()` or `Theme::classic_blue()`.
- Real desktop in tests: `Desktop::new(r, |r2| Some(Desktop::init_background(r2)))`; stub status/menu with `|_r| None`.
- Pattern for modal tests: queue Esc (`handle.push_key`), call `program.exec_view(Box::new(dialog))`, assert `Command::CANCEL` and inspect `handle.snapshot()` for rendered content — works because Esc→CANCEL is queued behind the modal from the first pump.

## Gotchas hit during implementation

- `clippy -D warnings` turns `dead_code` on unused public items into errors in a non-`pub` module — wire new views to a command in the same commit or the gate fails.
- `LogRecord.level` is `tracing::Level`: crates that only *read* `logs` need `tracing` as a dev-dependency to construct test records.
- `logs::RingHandle::new` is `pub(crate)` — external tests cannot mint handles; split modal construction into a `build_dialog(lines)` helper and test that instead.
- `EnvFilter::from_default_env()` yields an ERROR-only filter when `RUST_LOG` is unset — `info!` records never reach the ring buffer. Use `try_from_default_env().unwrap_or_else(|_| EnvFilter::new("info"))`.
