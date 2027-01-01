# Architecture Proposal: Multi-Language Slidecast Packer and Standalone HTML Viewer
<!-- Link base: write standard relative Markdown links resolved from this file's directory (docs/proposals/). -->

> **Note:** This proposal follows the workflow defined in [PROPOSAL.md](../../PROPOSAL.md).

- **Author:** oldienki + Antigravity
- **Created:** 2027-01-01
- **Status:** implemented
- **Implemented:** 2027-01-01

## 1. Summary

This proposal adds a host-side slidecast packaging command (`pack`) to [presentation.py](../../tools/presentation/presentation.py) and [deepdive.py](../../tools/deepdive/deepdive.py), backed by a shared stdlib Python module (`tools/presentation/slidecast_pack.py`) and a zero-dependency standalone single-page HTML previewer (`tools/presentation/slidecast_viewer.html`). It merges 1–3 localized slidecast bundles (for example `ru`, `en`, `es`, each with `light` and `dark` themes) into one portable `slidecast-pack` v1 JSON file (`<name>.slidecast.json`) alongside an interactive `<name>.preview.html` viewer that works directly via `file://` in both Blog layout (`736px` column) and fullscreen Presentation mode for human and AI-model visual verification.

## 2. Motivation

`presentation.py build --formats slidecast` and `deepdive.py build --formats slidecast` currently emit one directory per language (`output/slidecasts/<slug>/` or `output/deepdives/<slug>.slidecast/`) containing separate per-slide SVG/WebP files and `slidecast.json`. Two workflow gaps remain when authoring presentations in external repositories and publishing them to a static blog:

- **Cross-repository handoff friction:** Copying a 3-language, dual-theme pure-vector SVG deck across repositories currently requires copying 3 directories and 60–90 individual files rather than a single portable `<name>.slidecast.json` file.
- **No integrated multi-language, dual-theme preview:** `presentation.py preview` renders static PNGs for one deck at a time, which does not let an author or vision model interactively verify language switching (`ru`/`en`/`es`), theme switching (`light`/`dark`), subtitle placement, or responsive layout inside a narrow blog column (`736px`) versus fullscreen presentation mode.

## 3. Current Architecture

The `agentic` repository implements host-side stdlib Python CLIs (`tools/presentation/presentation.py`, `tools/deepdive/deepdive.py`) that orchestrate Dockerized renderers (`presentation-marp`, `presentation-typst`, `deepdive-kokoro`, `deepdive-piper`).

Relevant components:

- **Presentation CLI ([presentation.py](../../tools/presentation/presentation.py)):** Manages `init`, `list`, `check`, `check-parity`, `preview`, `build`, `watch`, and `build-image`. Silent slidecast bundles write to `output/slidecasts/<out_stem>/` with `slidecast.json` (`schema_version = 1`, `mode = "deck"`), `slides/light/*.{svg,webp}`, and `slides/dark/*.{svg,webp}`.
- **DeepDive CLI ([deepdive.py](../../tools/deepdive/deepdive.py)):** Manages `init`, `list`, `check`, `preview`, `build`, and `build-image`. Narrated slidecast bundles write to `output/deepdives/<slug>.slidecast/` with `slidecast.json` (`schema_version = 1`, `mode = "deepdive"`), `audio.m4a`, `subtitles.vtt`, and `slides/{light,dark}/*.{svg,webp}`.
- **Shared deck helpers ([deck_structure.py](../../tools/presentation/deck_structure.py)):** Provides structural parsing, parity comparison, and `atomic_replace_dir`.
- **Docker image workflows (`.github/workflows/presentation-*.yml`, `deepdive-*.yml`):** Watch only `deck_structure.py`, `common.py`, and `engines/<engine>/**`, so adding new host-side modules under `tools/presentation/` triggers zero unnecessary Docker rebuilds.

```mermaid
flowchart TD
    P["presentation.py build --formats slidecast"] --> SB["output/slidecasts/<slug>/ (1 lang, many files)"]
    D["deepdive.py build --formats slidecast"] --> NB["output/deepdives/<slug>.slidecast/ (1 lang, many files)"]
    SB --> MAN["Manual multi-dir copy & PNG-only preview"]
    NB --> MAN
```

## 4. Proposed Changes

### Structural Changes

1. **Shared Packaging Module (`tools/presentation/slidecast_pack.py`):**
   - Pure Python 3.11+ standard library module (zero third-party dependencies, zero Docker invocation).
   - Accepts 1–3 input slidecast bundle directories (resolved either by presentation/deepdive slug under `output/slidecasts/<slug>` or `output/deepdives/<slug>.slidecast`, or by explicit directory path).
   - Reads each bundle's `slidecast.json` (`schema_version == 1`), validates consistent `slide_format` (`"svg"` or `"webp"`), validates consistent theme sets (`themes`, requiring both `"light"` and `"dark"` or identical non-empty sets across packed bundles), validates distinct language codes (`ru`, `en`, `es`, or any non-empty BCP-47 tag), and enforces 1:1 `slide_id` parity across all packed languages (matching `check-parity` invariants). Allows per-language `mode` (`"deck"` or `"deepdive"`) so a narrated master language can pack alongside a silent localized deck. Validates `--default-lang` (defaults to the first target bundle's `lang`; raises `ValueError` if an explicit `--default-lang` is absent from packed bundles).
   - Rejects embedded raster payloads (`data:image/(?!svg\+xml\b)`) inside any SVG slide (preserving Typst's vector Mermaid `data:image/svg+xml` embeds) and verifies every referenced slide, audio, and subtitle file stays inside its bundle directory (path containment).
   - Produces the `slidecast-pack` v1 JSON file (`<name>.slidecast.json`) using atomic write (`tmp` + `os.replace`):
     - For `slide_format == "svg"`: inlines UTF-8 SVG text directly into `langs[lang].slides[i].light` and `.dark`. Silent vector decks emit literally **one** portable file (`<name>.slidecast.json`).
     - For narrated DeepDive bundles (`mode == "deepdive"`): inlines `subtitles.vtt` into `langs[lang].subtitles_vtt`, computes SHA-256 of `audio.m4a`, copies it beside the pack JSON as `<name>.<lang>.m4a`, and records `audio.file` and `audio.sha256`.
     - For `slide_format == "webp"`: computes SHA-256 of each WebP slide, copies unique slides into `<out_dir>/<name>.assets/<sha256>.webp`, and records relative paths (`<name>.assets/<sha256>.webp`) in `langs[lang].slides[i].light`/`.dark` plus `sha256` maps so both the local viewer and downstream blog importers resolve them cleanly.
   - Generates `<name>.preview.html` beside `<name>.slidecast.json` by default (opt-out via `--no-viewer`) from `tools/presentation/slidecast_viewer.html`, embedding the serialized `slidecast-pack` JSON inside `<script type="application/json" id="slidecast-data">` with `<` escaped as `\u003c` so `</script>` sequences can never break HTML parsing.

2. **Standalone Single-Page HTML Viewer (`tools/presentation/slidecast_viewer.html`):**
   - Zero external CDN dependencies; works offline directly via `file://` (reading the embedded `<script id="slidecast-data">` payload) as well as over HTTP via `?src=<url>` or interactively via file picker and drag-and-drop for any `.slidecast.json`.
   - Renders SVG slides inline inside a **Shadow DOM** root (guaranteeing zero ID collision, selectable text, and full Safari nested-SVG support) and WebP slides via `<img>`.
   - Uses SysNotes-compatible light (`#fdfdfd` / `#282728` / `#006cac`) and dark (`#212737` / `#eaedf3` / `#33e066`) CSS custom property tokens so preview fidelity matches the target blog.
   - **Inspection Toolbar & Layout Modes:**
     - Language switcher (`ru` / `en` / `es`) that preserves the active `slide_id` (and relative timeline offset in narrated mode).
     - Theme switcher (`light` / `dark`).
     - Layout mode switcher:
       - **Blog layout (`layout=blog`):** Renders the player inside a `736px` (`max-w-3xl`) centered article frame with sample heading/prose context and a **collapsible dropdown subtitle overlay below the presentation** (never covering slide content).
       - **Presentation mode (`layout=presentation`):** Renders a full-viewport 16:9 stage with controls and a **multi-line (2–3 lines) high-contrast subtitle overlay** at the bottom of the stage.
       - **Grid mode (`layout=grid`):** Renders all slides of the selected language and theme in a responsive contact sheet with slide numbers, `slide_id`, and headings so humans and AI vision models can inspect an entire deck in one screenshot.
     - Audio controls when `mode == "deepdive"` (`<audio>`, play/pause, progress scrubber with chapter markers, playback speed `0.75x`–`2x`, synchronized WebVTT subtitle display, default-off subtitles auto-enabled when page locale differs from audio language, manual `CC` toggle).
     - Speaker notes toggle (`N`) and keyboard shortcuts (`ArrowLeft`/`ArrowRight`, `Home`/`End`, `Space`, `C`, `F`, `T`).
     - Deterministic URL hash/query state (`#lang=ru&theme=dark&layout=blog&slide=2&cc=on` or `?lang=...`) so automated browsers and AI models can open any exact combination directly.

3. **CLI Integration ([presentation.py](../../tools/presentation/presentation.py) and [deepdive.py](../../tools/deepdive/deepdive.py)):**
   - Add `pack` subcommand to `presentation.py`:
     ```bash
     python3 agentic/tools/presentation/presentation.py pack <target> [<target> ...] \
       [--name <pack-id>] [--default-lang <lang>] [--out <path>] [--no-viewer]
     ```
     Resolves slugs against `output/slidecasts/<slug>` (or accepts existing directory paths directly). Default output: `output/slidecasts/<pack-id>.slidecast.json` (+ `<pack-id>.preview.html`).
   - Add `pack` subcommand to `deepdive.py`:
     ```bash
     python3 agentic/tools/deepdive/deepdive.py pack <target> [<target> ...] \
       [--name <pack-id>] [--default-lang <lang>] [--out <path>] [--no-viewer]
     ```
     Resolves slugs against `output/deepdives/<slug>.slidecast` (or accepts existing directory paths directly). Default output: `output/deepdives/<pack-id>.slidecast.json` (+ `<pack-id>.preview.html` + `<pack-id>.<lang>.m4a`).
   - Update [PRESENTATION.md](../../PRESENTATION.md), [DEEPDIVE.md](../../DEEPDIVE.md), [skills/presentation/SKILL.md](../../skills/presentation/SKILL.md), [skills/deepdive/SKILL.md](../../skills/deepdive/SKILL.md), and [docs/ARCHITECTURE.md](../ARCHITECTURE.md).

### Data and Type Changes

`slidecast-pack` v1 schema (`<name>.slidecast.json`):

```json
{
  "schema_version": 1,
  "pack_format": "slidecast-pack",
  "id": "uart-overview",
  "default_lang": "ru",
  "slide_format": "svg",
  "aspect_ratio": "16:9",
  "width": 960,
  "height": 540,
  "themes": ["light", "dark"],
  "langs": {
    "ru": {
      "mode": "deepdive",
      "engine": "piper",
      "title": "Обзор UART",
      "subtitle": "",
      "author": "",
      "date": "",
      "audio": {
        "file": "uart-overview.ru.m4a",
        "sha256": "<hex>",
        "codec": "aac",
        "sample_rate": 48000,
        "channels": 1,
        "duration_ms": 245000
      },
      "subtitles_vtt": "WEBVTT\n\n...",
      "slides": [
        {
          "id": "title",
          "index": 1,
          "heading": "Обзор UART",
          "chapter_index": 0,
          "notes": "",
          "light": "<svg ...>...</svg>",
          "dark": "<svg ...>...</svg>"
        }
      ],
      "chapters": [
        { "index": 1, "id": "intro.md", "title": "Opening", "slide_id": "title", "start_ms": 0, "end_ms": 45000 }
      ],
      "timeline": [
        { "start_ms": 0, "end_ms": 12400, "slide_id": "title", "chapter_index": 1 }
      ]
    }
  }
}
```

For silent `mode == "deck"`, `audio`, `subtitles_vtt`, and `timeline` are omitted. For `slide_format == "webp"`, `slides[i].light` and `.dark` store relative paths (`"<name>.assets/<sha256>.webp"`) and `slides[i].sha256` maps `{"light": "<hex>", "dark": "<hex>"}`.

### Concurrency and State Changes

- `slidecast_pack.py` runs synchronously and writes output files atomically (`tempfile` in target directory + `os.replace`) so interrupted runs never leave truncated `.slidecast.json` or `.preview.html` files.
- The HTML viewer is purely client-side and stateless beyond URL hash/query parameters and optional in-memory playback state.

### Integration Changes

- **Downstream blog importer compatibility:** `slidecast-pack` v1 matches the exact format consumed by SysNotes `upload-slidecast` (silent SVG decks require copying 1 file; narrated decks include sibling `<name>.<lang>.m4a` files discovered via `langs[lang].audio.file`).
- **CI and Docker:** No Dockerfile or GitHub Actions image workflow changes are needed; `just -f Justfile test` automatically runs the new unit test module under `tools/presentation/tests/`.

```mermaid
flowchart TD
    RU["Bundle RU (light + dark)"] --> PACK["slidecast_pack.py (host stdlib, no Docker)"]
    EN["Bundle EN (light + dark)"] --> PACK
    ES["Bundle ES (light + dark)"] --> PACK
    PACK --> JSON["name.slidecast.json (1 portable file)"]
    PACK --> HTML["name.preview.html (Blog / Presentation / Grid viewer)"]
    PACK -. "if narrated / webp" .-> BIN["name.<lang>.m4a / name.assets/*.webp"]
    JSON --> BLOG["Copy to blog -> ./upload-slidecast"]
    HTML --> QA["Human & AI Vision QA (file://, all langs & themes)"]
```

## 5. Trade-offs

### Benefits
- **One-file cross-repo transfer:** A 3-language, dual-theme pure-vector SVG deck becomes a single `.slidecast.json` file that copies cleanly from any engineering repository into a blog.
- **Zero-server visual verification:** Embedding the JSON into `<name>.preview.html` lets both authors and AI models open `file://...preview.html#lang=...&theme=...&layout=...` immediately without spinning up a local web server or hitting `file://` CORS blocks.
- **Zero Docker overhead:** Packing runs in milliseconds using host Python 3.11+ stdlib only and triggers no container rebuilds.
- **Shared contract across `presentation.py` and `deepdive.py`:** One module validates both silent decks and narrated deep dives.

### Costs and Risks
- **Duplicated preview HTML size for huge decks:** Embedding the full JSON into `<name>.preview.html` duplicates the JSON text on disk (locally under `output/`, which is transient/not committed to `blog`). Mitigation: Provide `--no-viewer` for automated pipelines and document that only `<name>.slidecast.json` (plus `.m4a` if narrated) is copied to the blog.
- **Script injection via untrusted SVG or `</script>` in JSON:** Raw JSON embedded in `<script>` could prematurely close the tag if slide text contains `</script>`. Mitigation: Escape `<` as `\u003c`, `>` as `\u003e`, and `&` as `\u0026` (or at minimum `</` -> `<\/` and `<` -> `\u003c`) when embedding JSON, and strip `<script>` elements before inserting SVG into Shadow DOM.
- **Language parity drift across bundles:** Packing bundles built from mismatched slide counts would break mid-playback language switching. Mitigation: Fail fast in `pack_slidecast()` when `slide_id` lists do not match 1:1 across languages.

### Alternatives Considered
- **Separate viewer requiring `python3 -m http.server`:** Rejected because opening a local `.html` file directly via `file://` is much faster for authors and avoids managing background HTTP server lifetimes during AI visual QA.
- **Packing inside Docker containers:** Rejected because reading already-built `output/` bundles and writing JSON/HTML needs zero container tools and belongs on the host CLI (consistent with `check-parity`).

## 6. Implementation Plan

Execute this proposal under [WORKFLOW.md](../../WORKFLOW.md) using the **Standard** change plan tier in `project/PLAN_slidecast_pack_and_viewer.md` (local-only; introduces a new public CLI subcommand and interchange schema).

1. **Task 1: Shared `slidecast_pack.py` Module and Schema Validation**
   - **Goal:** Implement `pack_slidecast()` and `render_viewer_html()` in `tools/presentation/slidecast_pack.py`.
   - **Files to touch:** `tools/presentation/slidecast_pack.py` (new).
   - **Approach:** Implement bundle discovery, `slidecast.json` v1 validation, path-containment checks (`resolve().relative_to(bundle_dir)`), 1:1 `slide_id` parity validation across languages, SVG raster-embed rejection (`data:image/(?!svg\+xml\b)`), SVG inlining, WebP and `.m4a` SHA-256 hashing and sibling copying, atomic JSON write, and HTML viewer embedding (`<` -> `\u003c`, `\u2028`/`\u2029` escaping).
   - **Tips and hints:** Keep `slidecast_pack.py` 100% Python 3.11+ stdlib (`hashlib`, `json`, `os`, `pathlib`, `re`, `shutil`, `tempfile`). Raise `ValueError` for invalid bundles/inputs so CLI wrappers cleanly print `[error]` and return exit code `1`.
   - **References:** `tools/presentation/deck_structure.py:50-80`, `tools/presentation/engines/typst/runner.py:72,1557-1579`, `tools/deepdive/common.py:1123-1157`.

2. **Task 2: Standalone Single-Page HTML Viewer Template (`slidecast_viewer.html`)**
   - **Goal:** Create a self-contained, zero-dependency HTML/CSS/JS viewer supporting Blog layout, Presentation mode, and Grid mode across all languages and themes.
   - **Files to touch:** `tools/presentation/slidecast_viewer.html` (new).
   - **Approach:** Build one HTML file with a sentinel placeholder (`<!--SLIDECAST_DATA_PLACEHOLDER-->`) replaced by `render_viewer_html()` when embedding data (and gracefully rendering an interactive dropzone/file-picker when opened without embedded data or via `?src=`). Render the slide stage inside a Shadow DOM host using SysNotes light/dark CSS tokens. Implement WebVTT parsing (`<v Speaker>`), default-off subtitles auto-enabled on page-locale/audio-lang mismatch, blog dropdown subtitle drawer below the presentation, presentation multi-line bottom overlay, slide-ID-aligned language switching, speaker notes drawer, keyboard shortcuts, and URL hash/query state sync (`#lang=...&theme=...&layout=...&slide=...&cc=...`).
   - **Tips and hints:** Use `textContent` (never `innerHTML`) for titles, headings, notes, and subtitle cues. Defensively strip `<script>` tags from parsed SVG before mounting in Shadow DOM. Keep CSS compact and readable with zero external fonts or CDN URLs.
   - **References:** SysNotes color palette (`#fdfdfd`/`#282728`/`#006cac` light, `#212737`/`#eaedf3`/`#33e066` dark, `736px` column width).

3. **Task 3: Wire `pack` Subcommand in `presentation.py` and `deepdive.py`**
   - **Goal:** Expose `pack` in both host CLIs with clear defaults, error reporting, and exit codes.
   - **Files to touch:** `tools/presentation/presentation.py` (modify), `tools/deepdive/deepdive.py` (modify).
   - **Approach:** Add `pack` subparser (`targets` nargs `+`, `--name`, `--default-lang`, `--out`, `--no-viewer`) and `cmd_pack()` in both CLIs. `presentation.py pack` resolves non-path targets against `output/slidecasts/<target>` and defaults `--out` to `output/slidecasts/<pack-id>.slidecast.json`; `deepdive.py pack` resolves non-path targets against `output/deepdives/<target>.slidecast` and defaults `--out` to `output/deepdives/<pack-id>.slidecast.json`. Import `slidecast_pack` from `tools/presentation/slidecast_pack.py` (using `sys.path` or `importlib` safely in `deepdive.py` matching existing sibling tool invocation style).
   - **Tips and hints:** Derive default `--name` from the first target's slug (stripping trailing `-ru`/`-en`/`-es` language suffix when packing multiple targets if `--name` is omitted, or keeping the exact slug for single-target packs). Validate flat pack name (`^[A-Za-z0-9][A-Za-z0-9._-]*$`).
   - **References:** `tools/presentation/presentation.py:490-519,652-660`, `tools/deepdive/deepdive.py:516-563,634-643`.

4. **Task 4: Triad Unit Tests and Live Smoke Check**
   - **Goal:** Achieve complete Triad test coverage for packaging, viewer generation, and both CLIs.
   - **Files to touch:** `tools/presentation/tests/test_slidecast_pack.py` (new).
   - **Approach:** Test Happy Path (packing 3-lang Typst SVG silent deck into 1 file + preview HTML; packing 2-lang narrated DeepDive SVG deck with `.m4a` + WebVTT; packing Marp WebP deck with deduplicated SHA-256 assets; CLI `presentation.py pack` and `deepdive.py pack`), Edge Cases (single-lang pack, `--no-viewer`, explicit directory paths, `</script>` escaping in slide titles/notes/VTT, `data:image/svg+xml` allowed in SVG), and Negative Cases (duplicate language code, mismatched `slide_id` across languages, mixed `svg` + `webp` formats, embedded `data:image/png` raster rejected, path traversal in `slidecast.json` file paths rejected, missing bundle directory, invalid pack name).
   - **Tips and hints:** Run with `PYTHONDONTWRITEBYTECODE=1 python3 -W error::ResourceWarning -m unittest discover -s tools/presentation/tests -v` and `just -f Justfile test`.
   - **References:** `tools/presentation/tests/test_typst_engine.py`, `docs/NOTES.md`.

5. **Task 5: Documentation Sync**
   - **Goal:** Document `pack` and the standalone preview viewer in workflow guides, skills, and architecture docs.
   - **Files to touch:** `PRESENTATION.md` (modify), `DEEPDIVE.md` (modify), `skills/presentation/SKILL.md` (modify), `skills/deepdive/SKILL.md` (modify), `docs/ARCHITECTURE.md` (modify).
   - **Approach:** Add `pack` commands and viewer inspection guidance (including URL hash parameters for Blog/Presentation/Grid review) to `PRESENTATION.md`, `DEEPDIVE.md`, and their skills. Update `docs/ARCHITECTURE.md` component summary. Ensure zero links to `docs/proposals/` and pass `just -f Justfile lint-self` and `agentic-lint.py check --root . --strict`.
   - **Tips and hints:** Follow `STYLE.md` for `docs/ARCHITECTURE.md` and keep `SKILL.md` files concise.
   - **References:** `PRESENTATION.md`, `DEEPDIVE.md`, `STYLE.md`.

## 7. Implementation Guidance

### Approach Rationale
- **One shared module (`tools/presentation/slidecast_pack.py`)** avoids duplicating schema validation, SHA-256 copying, and HTML viewer embedding between `presentation.py` and `deepdive.py`.
- **Single-file embedded `.preview.html`** solves the browser `file://` CORS restriction (`fetch()` fails on local files in Chrome/Firefox), allowing both human authors and headless/IDE browsers to inspect the exact packed bundle immediately without spawning a temporary web server.
- **Exact `slidecast-pack` v1 schema alignment** ensures a silent SVG presentation packed in any external repository copies into SysNotes as a single `.slidecast.json` file ready for `./upload-slidecast`.

### Prerequisites
- Read `docs/NOTES.md` (stdlib-only Python 3.11+, English-only docs/code/output, `Justfile` verification targets).
- Read `tools/presentation/presentation.py` (`cmd_check_parity` and `build_parser`) and `tools/deepdive/deepdive.py` (`build_parser` and sibling `presentation.py` resolution).
- Read `tools/presentation/engines/typst/runner.py:1557-1579` and `tools/deepdive/common.py:1123-1157` for the exact `slidecast.json` v1 bundle schema.

### Tips and Hints
- When `deepdive.py` imports `slidecast_pack.py` from `../presentation/slidecast_pack.py`, insert `str(Path(__file__).resolve().parent.parent / "presentation")` cleanly (or load via `importlib.util.spec_from_file_location`) without mutating global module state unexpectedly during tests.
- When serializing JSON for HTML embedding, always escape `<` -> `\u003c`, `>` -> `\u003e`, `&` -> `\u0026`, `\u2028` -> `\\u2028`, `\u2029` -> `\\u2029`.
- In `slidecast_viewer.html`, load sibling `<name>.<lang>.m4a` and `<name>.assets/*.webp` through native `<audio src>` and `<img src>` attributes rather than `fetch()`, because browsers allow relative media tags over `file://` while blocking `fetch()` on opaque origins.
- Keep all test runs clean of `__pycache__` using `PYTHONDONTWRITEBYTECODE=1`.

### Reference Material
- [NOTES.md](../NOTES.md) — Stdlib-only Python rules and verification commands (`just -f Justfile test`, `lint-self`).
- [PRESENTATION.md](../../PRESENTATION.md) & [DEEPDIVE.md](../../DEEPDIVE.md) — Authoring workflows and CLI command references.
- [presentation.py](../../tools/presentation/presentation.py) & [deepdive.py](../../tools/deepdive/deepdive.py) — Host CLI entry points.
- [deck_structure.py](../../tools/presentation/deck_structure.py) — Shared slide structure and atomic file/dir utilities.

## 8. Testing Strategy

- **Unit tests (`tools/presentation/tests/test_slidecast_pack.py`):**
  - Happy Path: multi-language SVG silent pack (1 JSON + preview HTML), multi-language DeepDive SVG pack (JSON + `.m4a` + WebVTT + preview HTML), Marp WebP pack (deduplicated `.assets/<sha256>.webp`), CLI invocation via `presentation.py pack` and `deepdive.py pack`.
  - Edge Cases: single-language pack, `--no-viewer`, explicit directory paths outside `output/`, `</script>` escaping in embedded viewer JSON, `data:image/svg+xml` allowed in SVG slides, default pack ID derivation.
  - Negative Cases: duplicate language codes, mismatched `slide_id` sequences across languages, mixed `svg` + `webp` slide formats, embedded raster `data:image/png` rejected, path traversal in `slidecast.json` slide/audio/subtitle paths rejected, missing bundle or invalid `schema_version`, invalid pack name.
- **Integration & live verification:**
  - Run `just -f Justfile test`, `just -f Justfile lint-self`, and `python3 scripts/agentic-lint.py check --root . --strict`.
  - Build a real multi-language Typst SVG + DeepDive test bundle and open the generated `<name>.preview.html` in a browser (`ide-browser`) across `ru`/`en`, `light`/`dark`, `Blog`/`Presentation`/`Grid` layouts, and subtitle modes to verify visual rendering end-to-end.
- **Invariant checks (carried into `PLAN_slidecast_pack_and_viewer.md`):**
  - `slidecast_pack.py` uses Python 3.11+ stdlib only and requires zero Docker invocations.
  - Packed multi-language bundles always enforce 1:1 `slide_id` parity and zero embedded raster `data:image/` payloads in SVG.
  - Embedded JSON inside `.preview.html` never contains raw `</script` sequences.
  - All four test suites and strict self-linting pass with zero warnings.

## 9. Open Questions

None. All format, CLI, and viewer layout requirements are resolved.

## Validation Record

- **Validated:** 2027-01-01 @ `736120a` (body `sha256:25a8a49389c6`)
- **Findings:** 0 critical, 3 warning, 1 note — all resolved in place
  - `warning` (#1): Section 6 Task 1 cited `tools/presentation/deck_structure.py:320-380` for `is_within_roots`/`atomic_replace_dir`, which actually live at lines 50–80; corrected anchor to `tools/presentation/deck_structure.py:50-80`.
  - `warning` (#2): Section 4 did not explicitly specify `--default-lang` validation, theme-set consistency across bundles, or per-language mixed `deck`/`deepdive` modes; amended Section 4 with explicit rules.
  - `warning` (#3): Section 7 did not warn implementers to load sibling `.m4a` and `.webp` via `<audio src>`/`<img src>` rather than `fetch()` for `file://` compatibility; added guidance to Section 7.
  - `note` (#1): Section 6 Task 2 referenced external consumer path `blog/src/styles/theme.css`; replaced with direct SysNotes palette values so internal path tracking stays clean.

