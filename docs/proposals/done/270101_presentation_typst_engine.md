# Architecture Proposal: Typst Vector SVG Presentation Engine

> **Note:** This proposal follows the workflow defined in [PROPOSAL.md](../../../PROPOSAL.md).

- **Author:** Alexey Sudachan & Antigravity
- **Created:** 2027-01-01
- **Status:** implemented
- **Implemented:** 2027-01-01

## 1. Summary

Add a second Dockerized presentation engine (`tools/presentation/engines/typst/`) powered by the Typst CLI, `mmdc` (Mermaid), and `svgo` to compile lightweight, pure-vector, dual-theme (`light` and `dark`) SVG slidecast bundles (`slidecast.json` v1 with `"slide_format": "svg"`).
Support both engine-neutral Markdown segments (`.md`) via a pure-stdlib Markdown-to-Typst translator and native Typst segments (`.typ`), enforce a strict vector-only invariant (rejecting raster images and embedded `data:image/` payloads; authors use `engine = "marp"` when raster images are needed), and detect slide overflow deterministically without a browser via `typst query`.

## 2. Motivation

- `tools/presentation/` currently provides only `engines/marp/`, which emits raster WebP slides for `slidecast` bundles because Marp wraps HTML inside `<svg><foreignObject>` rather than producing standalone pure vector SVG.
- Lightweight text, code, table, and diagram presentations (silent inline blog decks and narrated deep dives) benefit from small, Git-trackable, pure vector SVG slides with infinite zoom sharpness across HiDPI displays and fullscreen mode.
- The `slidecast.json` v1 contract implemented in `9b6978f`–`3013d3d` already supports `"slide_format": "svg"` alongside `"webp"`. Adding `engines/typst/` completes the hybrid dual-theme authoring pipeline so `deepdive.py --formats slidecast` and consumer blog importers ingest vector SVG decks with zero contract changes.
- `tools/presentation/presentation.py:cmd_check` currently restricts host-only `--static-only` execution to `engine.name == "marp"`, and `cmd_init` defaults `--formats` to `"pdf,html"` regardless of engine. Generalizing these two hooks allows `typst` (and future engines) to integrate cleanly.

## 3. Current Architecture

- `tools/presentation/presentation.py` discovers engines dynamically by scanning `tools/presentation/engines/<engine>/Dockerfile`, runs containers via `run_engine_container()` (`--manifest`, `--repo-root`, `--cache-dir`, `--output-dir`, `--slidecast-dir`), builds Docker images with context `tools/presentation/`, and provides `init`, `list`, `check`, `check-parity`, `preview`, `build`, `watch`, and `build-image`.
- `tools/presentation/deck_structure.py` provides pure-stdlib `split_slides()`, `strip_yaml_frontmatter()`, `slide_id_for_parts()`, `extract_speaker_notes()`, `extract_deck_structure()`, and `check_deck_parity()`.
- `tools/presentation/engines/marp/` renders `pdf`, `html`, `pptx`, and dual-theme WebP `slidecast` bundles (`output/slidecasts/<out_stem>/slidecast.json`).
- `tools/deepdive/common.py` (`load_slidecast_manifest`, `assemble_slidecast`) already copies theme slide files and preserves `slide_format` agnostically from `output/slidecasts/<doc>/slidecast.json`.
- `Justfile` defines `build-presentation-image engine="marp"` and `publish-presentation-image` (currently hardcoded to `marp`), and `.github/workflows/presentation-marp.yml` builds and pushes `ghcr.io/<owner>/presentation-marp:latest` from context `./tools/presentation`.

```mermaid
flowchart TD
    PCLI["presentation.py"] --> MARP["engines/marp/runner.py (WebP slidecast, PDF, HTML, PPTX)"]
    PCLI --> DS["deck_structure.py (Markdown only)"]
    MARP --> SC["output/slidecasts/<doc>/slidecast.json"]
    SC --> DD["deepdive.py --formats slidecast"]
```

## 4. Proposed Changes

### 4.1 Strictly Vector SVG Scope (`engines/typst/`)

Scope `engines/typst/` strictly to lightweight pure-vector SVG presentations:

- **Supported actions and formats:**
  - `check`: static density lint, strict vector-only asset check, and deterministic multi-page overflow check via `typst query` across resolved themes (`light`, `dark`, or `all`).
  - `preview`: renders PNG slide previews (`typst compile --format png --ppi 150`) into `.cache/presentation/<doc>/slides[-light|-dark]/` + `manifest.json` (syncing canonical `slides/` atomically on `--theme all`) for visual verification and `deepdive.py --formats mp4` compatibility.
  - `build`: supports **only** `formats = ["slidecast"]` (writes `output/slidecasts/<out_stem>/` with `slidecast.json` v1, `"engine": "typst"`, `"slide_format": "svg"`, and `slides/{light,dark}/01.svg ...`).
  - `pdf`, `html`, `pptx`, and `watch` are explicitly rejected with a clear error message directing authors to `engine = "marp"`.
- **Strict vector-only invariant (no raster images):**
  - Reject any non-SVG local image asset reference (`.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`, `.bmp`, etc.) during `check`, `preview`, and `build` with a clear error explaining that `typst` is strictly for pure-vector presentations and `engine = "marp"` handles raster images.
  - After `typst compile --format svg` and `svgo`, scan every generated `.svg` slide for `data:image/` (case-insensitive) and fail the build if any embedded raster data URI is present.

### 4.2 Segment Input Formats and Markdown-to-Typst Translator (`md_to_typst.py`)

Create `tools/presentation/engines/typst/md_to_typst.py` (pure Python 3.11+ stdlib) supporting two segment types seamlessly:

- **Engine-neutral Markdown segments (`.md`, default):**
  - Splits slides via `deck_structure.split_slides()` and extracts speaker notes via `deck_structure.extract_speaker_notes()`.
  - Translates the standard presentation Markdown subset into Typst markup:
    - Slide directives from HTML comments (`<!-- _class: compact|lead|section -->`).
    - Headings (`#`, `##`, `###`), bullet lists (`-`, `*`, `+`), numbered lists (`1.`), blockquotes (`>`), inline formatting (`**bold**`, `*italic*`, `` `code` ``, `[text](url)`), and fenced code blocks (preserving language tag for Typst's built-in syntax highlighter).
    - Markdown pipe tables (`| h1 | h2 |` + separator row + body rows) -> `#table(...)`.
    - Local `.svg` image references (`![alt](assets/foo.svg)` or `<img src="assets/foo.svg">`) and pre-rendered Mermaid SVG files -> `#align(center)[#image("<rel_path>", fit: "contain", height: auto)]` (paths resolved relative to `--root /workspace/repo` so Typst reads cached Mermaid SVGs and repo assets cleanly without leaving `repo_root`).
    - Built-in Marp layout helpers: `<div class="callout[.ok|.warn|.err]">`, `<div class="two-cols|two-cols-wide-left|two-cols-wide-right">`, `<span class="badge">`, and `<div class="caption">` mapped to matching Typst helper functions (`#callout(...)`, `#two_cols(...)`, `#badge(...)`, `#caption(...)`).
  - Properly escapes Typst special characters (`#`, `$`, `@`, `<`, `>`, `*`, `_`, `\`, `[`, `]`, `` ` ``) in plain prose while preserving code blocks and links.
- **Native Typst segments (`.typ`):**
  - Segments ending in `.typ` pass through directly as Typst slide bodies without Markdown translation.
  - Split into slides on standalone `// ---` lines outside fenced raw blocks (` ``` `).
  - Extract speaker notes from `// note: ...` lines (or `/* note: ... */` blocks) outside raw blocks so `slidecast.json` carries speaker notes for `.typ` segments as well.
  - Scan `#image("...")` calls outside raw blocks during `check`, `preview`, and `build` to enforce `is_within_roots`, file existence, and strict `.svg`-only extension (rewriting local relative paths to repo-root-relative `/<rel>` paths for `typst --root`).

### 4.3 Dual Built-in Themes (`themes/clean-light.typ`, `themes/technical-dark.typ`)

- Create `tools/presentation/engines/typst/themes/clean-light.typ` and `technical-dark.typ` defining:
  - Color palettes matching `engines/marp/themes/clean-light.css` and `technical-dark.css` (`bg`, `bg_subtle`, `bg_code`, `fg`, `fg_muted`, `accent`, `accent_soft`, `border`, `ok_bg`, `ok_border`, `warn_bg`, `warn_border`, `err_bg`, `err_border`).
  - Typography (`Inter`, `Noto Sans`, `DejaVu Sans` for body; `JetBrains Mono` for code) and clean slide geometry:
    - `16:9`: `960pt x 540pt` (renders `1600x900` PNG at `120 ppi`, crisp integer `viewBox="0 0 960 540"`).
    - `4:3`: `960pt x 720pt` (`1200x900` PNG at `90 ppi` or `1600x1200` at `120 ppi`).
  - Shared slide layout helpers (`slide_frame`, `title_slide`, `section_slide`, `callout`, `two_cols`, `badge`, `caption`) supporting `compact`, `lead`, and `section` variants, header, footer, and slide pagination.
- Custom `.typ` themes resolve in the same order as Marp themes (`src_dir/<path>`, `repo_root/<path>`, `docs/presentations/themes/<name>.typ`, built-in `themes/<name>.typ`) with strict `is_within_roots(..., [repo_root])` containment.

### 4.4 Typst Runner (`tools/presentation/engines/typst/runner.py`)

Implement `runner.py` exposing the exact same container CLI contract as `engines/marp/runner.py` (`--manifest`, `--repo-root`, `--cache-dir`, `--output-dir`, `--slidecast-dir`, `--action check|preview|build|watch`, `--variant`, `--segment`, `--formats`, `--theme`, `--force`, `--static-only`, `--strict`):

- **Deterministic overflow detection (`action_check`):**
  - Emit `#context metadata((id: "<slide_id>", page: here().page())) <slide-marker>` at the start of every slide plus `#context metadata((id: "__end__", page: here().page())) <slide-marker>` at the end of the final slide.
  - Run `typst query --root <repo_root> --field value <deck.typ> "<slide-marker>"` with bounded timeout `TYPST_TIMEOUT_SECS = 120` to obtain `[{"id": "...", "page": 1}, ..., {"id": "__end__", "page": N}]`.
  - Compute each slide's page span (`next_page - cur_page`; last slide: `end_page - cur_page + 1`). Any slide with `page_span > 1` produces a deterministic overflow error naming the exact `slide_id`, `source`, and extra page count — zero headless browser needed.
  - Run across both `light` and `dark` themes when `--theme` resolves to `"all"` (default when `"slidecast"` is in `formats`).
- **Mermaid preprocessing:**
  - Reuse the exact same `build_mermaid_config(cfg, theme_name, is_dark=...)` and `render_mermaid_svg()` SHA256 cache contract in `.cache/presentation/mermaid/` (so light/dark Mermaid SVGs are cached and never re-rendered unnecessarily; `mmdc` is invoked with bounded timeout `MMDC_TIMEOUT_SECS = 120`).
- **SVG `slidecast` build (`action_build`):**
  - For each theme (`light`, `dark`):
    1. Stitch and compile `.typ` -> per-slide SVGs via `typst compile --root <repo_root> --format svg <deck.typ> <tmp>/slide-{0p}.svg`, sorting rendered files by parsed integer page number (`int(re.search(r"(\d+)$", p.stem).group(1))`).
    2. Verify compiled SVG count equals stitched slide count (catches any unexpected page spill even if `build` runs directly).
    3. Optimize each SVG via `svgo` v4 (`SVGO_TIMEOUT_SECS = 60`) with a deterministic per-slide ID prefix via a generated `svgo.config.mjs` (`plugins: ["preset-default", { name: "prefixIds", params: { prefix: "s01", delim: "-" } }]`; SVGO v4 `preset-default` preserves `viewBox` by default without `removeViewBox: false`) so mounting multiple slide SVGs into one HTML document never collides on `<defs>` IDs.
    4. Assert zero `data:image/` embedded raster payloads in the optimized SVG text.
    5. Extract integer `width` and `height` from the root `<svg viewBox="0 0 W H">` attribute (`svg_dimensions()`).
  - Write `slidecast.json` v1 (`"engine": "typst"`, `"slide_format": "svg"`, `"themes": ["light", "dark"]`, `"slides"`, `"chapters"`) into a sibling staging temp directory and swap into `output/slidecasts/<out_stem>/` via `atomic_replace_dir()` with `finally` cleanup.
  - Track per-format `inputs_hash` (hashing manifest, segments, referenced SVG assets, both `.typ` theme files, and `SLIDECAST_SCHEMA_VERSION`) in `build-state-<variant>.json`.
- **Visual preview (`action_preview`):**
  - Compile via `typst compile --root <repo_root> --format png --ppi 120 <deck.typ> <slides_dir>/slide.{0p}.png` (`1600x900` for `16:9`), sorting rendered PNGs by parsed integer page number, write `manifest.json`, and atomically sync canonical `slides/` on `--theme all`.

### 4.5 Host CLI, `deck_structure.py`, Docker, CI, and Docs

- **`tools/presentation/deck_structure.py`:**
  - Add `split_typst_slides(text: str) -> list[str]` (splits on standalone `// ---` outside fenced raw blocks), `extract_typst_speaker_notes(slide_typ: str) -> str`, and update `extract_deck_structure()` to dispatch by segment extension (`.typ` vs `.md`) so `presentation.py check-parity` works across `.md` and `.typ` decks seamlessly.
  - Move shared `atomic_replace_dir()` helper into `deck_structure.py` (or keep it shared between `marp/runner.py` and `typst/runner.py` to avoid duplication).
- **`tools/presentation/presentation.py`:**
  - In `cmd_check()`: generalize `--static-only` host execution from `if args.static_only and engine.name == "marp":` to `if args.static_only and (engine.dockerfile_dir / "runner.py").is_file():` so `typst` also supports zero-Docker `--static-only` checks.
  - In `cmd_init()`: change `--formats` default to `None`, resolve default by engine (`"slidecast"` for `"typst"`, `"pdf,html"` for `"marp"`), and validate engine-specific allowed formats (`{"slidecast"}` for `"typst"`, exiting with a clear hint to use `--engine marp` for `pdf`/`html`/`pptx`). Emit `[themes]` and `[engine.typst]` when initializing a `typst` deck.
  - In `cmd_watch()`: if `engine.name == "typst"`, exit cleanly with an informative error pointing to `preview`/`build` (or `marp` for live watch).
- **Docker, CI, and `Justfile`:**
  - Add `tools/presentation/engines/typst/Dockerfile` (`node:22-bookworm-slim`, pinned Typst release download verified by `uname -m` for `x86_64`/`aarch64`, `chromium`, fonts, `python3`, `@mermaid-js/mermaid-cli`, `puppeteer-core`, `svgo@^4.0.0`, copying `deck_structure.py` and `engines/typst/*`).
  - Add `.github/workflows/presentation-typst.yml` mirroring `presentation-marp.yml` (context `./tools/presentation`, file `./tools/presentation/engines/typst/Dockerfile`, image `ghcr.io/<owner>/presentation-typst:latest`, path filter `tools/presentation/deck_structure.py`, `tools/presentation/engines/typst/**`, `.github/workflows/presentation-typst.yml`).
  - Parameterize `Justfile:publish-presentation-image engine="marp"` using `presentation_image_prefix` (matching `deepdive_image_prefix`) while keeping `PRESENTATION_MARP_IMAGE` precedence when `engine == "marp"`.
- **Documentation:**
  - Update `PRESENTATION.md` and `skills/presentation/SKILL.md` to document `engine = "typst"`, SVG-only `slidecast` scope, pure-vector invariant, `.typ` segments, `typst query` overflow checks, and `build-image --engine typst`.

```mermaid
flowchart TD
    PCLI["presentation.py"] --> MARP["engines/marp (WebP slidecast, PDF, HTML, PPTX)"]
    PCLI --> TYPST["engines/typst (Pure SVG slidecast + PNG preview)"]
    PCLI --> DS["deck_structure.py (.md + .typ)"]
    TYPST --> TCLI["typst compile/query"]
    TYPST --> MMDC["mmdc (Mermaid SVG cache)"]
    TYPST --> SVGO["svgo (prefixIds + minify)"]
    TYPST --> SC["output/slidecasts/<doc>/slidecast.json (slide_format=svg)"]
    SC --> DD["deepdive.py --formats slidecast"]
```

## 5. Trade-offs

### Benefits
- **Ultra-lightweight pure-vector slidecasts:** Typst compiles crisp, browser-independent SVG slides optimized by SVGO with zero `<foreignObject>` quirks and zero embedded base64 rasters.
- **Zero-browser overflow checks:** `typst query` detects exact slide-level overflow in milliseconds without launching Chromium.
- **Drop-in compatibility:** Emits the exact `slidecast.json` v1 schema already consumed by `deepdive.py --formats slidecast` and SysNotes, and supports existing Markdown segments out of the box alongside native `.typ` segments.
- **Clear engine specialization:** Marp owns raster-heavy decks, PDF, HTML, PPTX, and `watch`; Typst owns lightweight pure-vector SVG slidecasts.

### Costs and Risks
- **Container image size (~550–650 MB):** Including `chromium` + `@mermaid-js/mermaid-cli` keeps 100% Mermaid syntax parity with Marp at the cost of image size. *Mitigation:* Built once in GHCR CI and pulled locally; Chromium is only spawned when a Mermaid diagram misses the SHA256 cache.
- **Markdown-to-Typst translation edge cases:** Exotic inline HTML in `.md` segments cannot be translated arbitrarily into Typst. *Mitigation:* Support the full documented `PRESENTATION.md` helper vocabulary (`.callout`, `.two-cols*`, `.badge`, `.caption`, tables, lists, code, Mermaid) and allow native `.typ` segments whenever advanced Typst layout or math is needed.
- **Typst SVG glyph paths vs. `<text>`:** Typst encodes glyphs as deduplicated `<path>` defs for universal font fidelity, so text on Typst SVGs is non-selectable in browsers. *Mitigation:* Speaker notes in `slidecast.json` and `.vtt` transcripts provide full searchable/copyable text in SysNotes.

### Alternatives Considered
- **Using `beautiful-mermaid` instead of `mmdc` to drop Chromium:** Rejected because `beautiful-mermaid` supports only a subset of Mermaid syntax and would break engine portability when switching a deck from `marp` to `typst`.
- **Supporting `pdf` and `html` inside `engines/typst/`:** Rejected per user direction — keeping `typst` strictly focused on pure-vector SVG `slidecast` bundles avoids duplicating PDF/HTML maintenance already handled by `marp`.
- **Allowing raster images inside Typst SVGs via an opt-in flag:** Rejected per user direction — enforcing a strict pure-vector invariant guarantees Git-tracked SVG decks stay small and directs raster-heavy decks cleanly to `marp`.

## 6. Implementation Plan

Execute this proposal through the Planning and Execution Workflow (`WORKFLOW.md`) using the **Standard** plan tier in `project/PLAN_presentation_typst_engine.md`.
Triggered `WORKFLOW.md` High-Risk Categories: **public API or public interface** (new engine `typst`, `deck_structure.py` `.typ` support, `presentation.py` `--static-only`/`init` behavior) and **deployment configuration or infrastructure** (`tools/presentation/engines/typst/Dockerfile`, `.github/workflows/presentation-typst.yml`, `Justfile`). Use `Risk Tier: high:public-api,infrastructure` and `Verification Tier: dependency` in the plan.

### Phase 1 — Shared `.typ` Structure, Host CLI Generalization, and `md_to_typst.py`
- **Goal:** Support `.typ` segments in `deck_structure.py`, deduplicate `atomic_replace_dir()`, generalize `presentation.py` for non-Marp engines (`--static-only`, `init --engine typst` with engine format validation, `watch` guard), and implement the pure-stdlib Markdown-to-Typst translator.
- **Files to touch:**
  - `tools/presentation/deck_structure.py`
  - `tools/presentation/engines/marp/runner.py`
  - `tools/presentation/presentation.py`
  - `tools/presentation/engines/typst/md_to_typst.py` (new)
  - `tools/presentation/tests/test_presentation.py`
  - `tools/presentation/tests/test_typst_engine.py` (new)
- **Approach:**
  1. Add `split_typst_slides()`, `extract_typst_speaker_notes()`, and `atomic_replace_dir()` to `deck_structure.py`, import `atomic_replace_dir` in `engines/marp/runner.py` (removing its local duplicate), and dispatch `.typ` vs `.md` in `extract_deck_structure()` so `check-parity` works identically on `.typ` decks.
  2. In `presentation.py`: generalize `--static-only` check to `(engine.dockerfile_dir / "runner.py").is_file()`; default `init --formats` to `"slidecast"` when `--engine typst`, validate engine-specific allowed formats (`{"slidecast"}` for `typst`), and emit `[themes]` + `[engine.typst]`; reject `watch` cleanly for `typst`.
  3. Implement `engines/typst/md_to_typst.py` translating headings, bullets, numbered lists, inline emphasis/code/links, fenced code blocks, pipe tables, `.svg` images, Mermaid placeholders, and Marp layout helper divs (`.callout`, `.two-cols*`, `.badge`, `.caption`) into Typst calls with safe Typst escaping.
- **Tips and hints:**
  - Ensure Typst escaping does not double-escape URLs inside `#link("...")[...]` or raw fenced code blocks.
  - Keep `md_to_typst.py` 100% pure Python stdlib so unit tests run directly on host without Docker.
- **References:**
  - `tools/presentation/deck_structure.py`
  - `tools/presentation/presentation.py` (`cmd_init`, `cmd_check`, `cmd_watch`)
  - `PRESENTATION.md` (Segment Authoring & Built-in Layouts table)

### Phase 2 — Typst Dual Themes and `engines/typst/runner.py`
- **Goal:** Implement built-in `clean-light.typ` and `technical-dark.typ` themes and the complete `engines/typst/runner.py` (`check`, `preview`, `build --formats slidecast`).
- **Files to touch:**
  - `tools/presentation/engines/typst/themes/clean-light.typ` (new)
  - `tools/presentation/engines/typst/themes/technical-dark.typ` (new)
  - `tools/presentation/engines/typst/runner.py` (new)
  - `tools/presentation/tests/test_typst_engine.py`
- **Approach:**
  1. Write `clean-light.typ` and `technical-dark.typ` matching the color palette and typography tokens of `engines/marp/themes/*.css` (`960pt x 540pt` for `16:9`, `960pt x 720pt` for `4:3`, slide helpers `slide_frame`, `title_slide`, `section_slide`, `callout`, `two_cols`, `badge`, `caption`).
  2. Implement `runner.py` reusing `deck_structure.py` (`parse_manifest`, `resolve_theme_variants`, `is_within_roots`, `atomic_replace_dir`, `slide_id_for_parts`, `extract_speaker_notes`).
  3. Enforce strict format allowlist (`SUPPORTED_FORMATS = {"slidecast"}`) and strict vector-only asset allowlist (`.svg` only; reject `.png`/`.jpg`/`.jpeg`/`.webp`/`.gif`/`.bmp` with clear message pointing to `engine = "marp"`), scanning both Markdown image refs and native `.typ` `#image("...")` calls (outside raw blocks).
  4. Implement `action_check()`: density lint + asset validation + `typst query --field value <deck.typ> "<slide-marker>"` reading `#context metadata((id: ..., page: here().page())) <slide-marker>` (`TYPST_TIMEOUT_SECS = 120`) across resolved themes (`light`, `dark`, `all`).
  5. Implement `action_preview()`: `typst compile --format png --ppi 120` into `.cache/presentation/<doc>/slides[-light|-dark]/` + `manifest.json` (numeric page sort) with atomic canonical `slides/` sync on `--theme all`.
  6. Implement `action_build()` for `"slidecast"`: dual-theme `typst compile --format svg` (numeric page sort), `svgo` v4 optimization with deterministic per-slide `prefixIds` (`prefix: "s01"`, `delim: "-"`, `SVGO_TIMEOUT_SECS = 60`), zero `data:image/` raster check, `svg_dimensions()` from `viewBox`, `slidecast.json` v1 (`"engine": "typst"`, `"slide_format": "svg"`), per-format `inputs_hash` in `build-state-<variant>.json`, and atomic directory swap.
- **Tips and hints:**
  - Always invoke `typst compile` and `typst query` with `--root <repo_root>` and use repo-root-relative paths (`/<rel>`) inside generated `.typ` `#image(...)` calls so Typst can read both `docs/presentations/src/<doc>/assets/*.svg` and `.cache/presentation/mermaid/*.svg` while staying strictly contained inside `repo_root`.
  - Pass a generated temporary `svgo.config.mjs` per slide with `plugins: ["preset-default", { name: "prefixIds", params: { prefix: f"s{idx:02d}", delim: "-" } }]` (do not pass removed `removeViewBox: false` in SVGO v4).
  - Use `PYTHONDONTWRITEBYTECODE=1` and test with `-W error::ResourceWarning`.
- **References:**
  - `tools/presentation/engines/marp/runner.py` (`resolve_theme_variants`, `build_mermaid_config`, `render_mermaid_svg`, `build_slidecast_chapters`, `action_build`)
  - `tools/presentation/engines/marp/themes/clean-light.css` and `technical-dark.css`

### Phase 3 — Dockerfile, GitHub Actions Workflow, and `Justfile`
- **Goal:** Package `presentation-typst` cleanly for local builds and GHCR publishing.
- **Files to touch:**
  - `tools/presentation/engines/typst/Dockerfile` (new)
  - `.github/workflows/presentation-typst.yml` (new)
  - `Justfile`
  - `tools/presentation/tests/test_typst_engine.py`
- **Approach:**
  1. Write `tools/presentation/engines/typst/Dockerfile` on `node:22-bookworm-slim`: install `ca-certificates`, `curl`, `xz-utils`, `chromium`, Cyrillic/Latin fonts, `python3`; download pinned Typst release archive matching `TARGETARCH` (`x86_64-unknown-linux-musl` / `aarch64-unknown-linux-musl`) into `/usr/local/bin/typst`; install `@mermaid-js/mermaid-cli`, `puppeteer-core`, and `svgo`; copy `deck_structure.py` and `engines/typst/*` from `./tools/presentation` context; set `ENTRYPOINT ["python3", "/opt/presentation-typst/runner.py"]`.
  2. Add `.github/workflows/presentation-typst.yml` publishing `ghcr.io/<owner>/presentation-typst:latest` and `sha-<short>` on `main`/`master` pushes touching `tools/presentation/deck_structure.py`, `tools/presentation/engines/typst/**`, or `.github/workflows/presentation-typst.yml`.
  3. Update `Justfile:publish-presentation-image engine="marp"` to support `just publish-presentation-image typst` cleanly (defaulting to `marp` for backwards compatibility).
  4. Add unit tests verifying `discover_engines()` finds `"typst"` and `build-image --engine typst` uses `tools/presentation/` context and `engines/typst/Dockerfile`.
- **Tips and hints:**
  - Pin the Typst release version (for example `v0.13.1` or latest verified stable release) as an `ARG TYPST_VERSION=...` in `Dockerfile` for reproducible builds.
- **References:**
  - `tools/presentation/engines/marp/Dockerfile`
  - `.github/workflows/presentation-marp.yml`
  - `Justfile`

### Phase 4 — Documentation and Verification
- **Goal:** Document `engine = "typst"` and verify all framework test and self-lint gates.
- **Files to touch:**
  - `PRESENTATION.md`
  - `skills/presentation/SKILL.md`
- **Approach:**
  1. Document `engine = "typst"`, SVG-only `slidecast` scope, pure-vector rule (use `marp` for raster images), `.typ` segment syntax (`// ---`), `typst query` overflow checks, and `build-image --engine typst` in `PRESENTATION.md`.
  2. Update `skills/presentation/SKILL.md` description to mention Typst SVG engine alongside Marp.
  3. Run `just -f Justfile test`, `just -f Justfile lint-self`, and `python3 scripts/agentic-lint.py check --root . --strict`.
- **References:**
  - `docs/NOTES.md`
  - `STYLE.md` (zero links to `docs/proposals/`)

## 7. Implementation Guidance

### Approach Rationale
- **Why Typst for SVG slidecasts:** Typst compiles directly to self-contained per-page SVG with exact typography, syntax-highlighted code, tables, and embedded vector Mermaid SVGs in milliseconds, avoiding browser `<foreignObject>` limitations.
- **Why strictly pure-vector in Typst:** Keeping raster images exclusively in `marp` (WebP in R2) and pure vectors in `typst` (SVG in Git) preserves clean size budgets (~15–50 KB per slide) and prevents accidental multi-megabyte base64 blobs from entering consumer Git repositories.
- **Why `svgo` with per-slide `prefixIds`:** Typst generates short glyph IDs (`g0`, `g1`, …) inside `<defs>` on every page; deterministic per-slide prefixes (`s01-`, `s02-`) guarantee zero DOM ID collisions when downstream players mount multiple SVGs.

### Prerequisites
- Read `tools/presentation/deck_structure.py`, `tools/presentation/presentation.py`, and `tools/presentation/engines/marp/runner.py` to match existing CLI flags, `slidecast.json` v1 schema, and atomic directory swap patterns.
- Read `docs/NOTES.md` (Python 3.11+ stdlib-only rule for host scripts; `just -f Justfile test` and `lint-self` verification gates).

### Tips and Hints
- Avoid duplicating `atomic_replace_dir()` — place it in `tools/presentation/deck_structure.py` and import it from both `marp/runner.py` and `typst/runner.py`.
- Always bound `typst`, `mmdc`, and `svgo` subprocess calls with explicit timeouts (`TYPST_TIMEOUT_SECS`, `MMDC_TIMEOUT_SECS`, `SVGO_TIMEOUT_SECS`) and convert `TimeoutExpired` into clear `RuntimeError` messages.
- Verify `svg_dimensions()` handles both integer and decimal `viewBox="0 0 960 540"` / `viewBox="0 0 960.0 540.0"` values cleanly.
- Never link to `docs/proposals/` from `PRESENTATION.md` or `skills/presentation/SKILL.md`.

### Reference Material
- `docs/ARCHITECTURE.md` — Agentic framework module boundaries and Docker trust boundaries.
- `docs/NOTES.md` — Stdlib-only host constraint and test/lint commands.
- `lang/python/PYTHON_ARCHITECT.md` — Subprocess safety, path containment, timeouts, and atomic writes.
- `tools/presentation/deck_structure.py` — Shared slide splitting, speaker notes, and parity verification.
- `tools/presentation/engines/marp/runner.py` — Reference `slidecast.json` v1 builder and Mermaid cache implementation.
- `tools/deepdive/common.py` (`load_slidecast_manifest`, `assemble_slidecast`) — Downstream consumer of `slidecast.json` v1 bundles.

## 8. Testing Strategy

### Unit Tests (No Docker Required)
- **`tools/presentation/tests/test_typst_engine.py`:**
  - *Happy path:*
    - `md_to_typst.py` translating headings, bullets, ordered lists, bold/italic/code/links, fenced code blocks, tables, `.callout`/`.ok`/`.warn`/`.err`, `.two-cols*`, `.badge`, `.caption`, `_class: compact`, `.svg` image references, and Mermaid SVGs into valid Typst markup.
    - `deck_structure.py` splitting `.typ` segments on `// ---` (ignoring `// ---` inside fenced raw blocks), extracting `.typ` speaker notes, and running `check-parity` across `.typ` decks.
    - `typst/runner.py` `action_check` detecting zero overflow when `typst query` returns consecutive page numbers (`1, 2, 3`) and reporting exact `slide_id` overflow when a slide spans `> 1` page.
    - `typst/runner.py` `action_build --formats slidecast` with faked `typst` and `svgo` producing `output/slidecasts/<doc>/slidecast.json` (`engine="typst"`, `slide_format="svg"`, `width=960`, `height=540`, `themes=["light", "dark"]`, `slides/{light,dark}/01.svg ...`), verifying per-slide ID prefix config passed to `svgo`, up-to-date skip on repeat build, and rebuild when `dark.typ` changes.
    - `typst/runner.py` `action_preview --theme all` rendering PNGs into `slides-light/` and `slides-dark/` while atomically syncing `slides/manifest.json`.
    - End-to-end compatibility check: `deepdive/common.py:load_slidecast_manifest()` successfully loads a Typst-generated `"slide_format": "svg"` bundle!
    - `presentation.py`: `discover_engines()` includes `"typst"`, `init --engine typst` defaults to `formats = ["slidecast"]`, `check --static-only` runs host-only `typst/runner.py`, and `build-image --engine typst` uses `tools/presentation/` context.
  - *Edge cases:*
    - Custom `.typ` theme under `docs/presentations/themes/` receives dark Mermaid palette when configured under `[themes] dark = ...`.
    - Decimal `viewBox="0 0 960.5 540.0"` parsed cleanly by `svg_dimensions()`.
    - `--variant` builds into `output/slidecasts/<doc>-<variant>/`.
    - Special Typst characters (`#`, `$`, `@`, `<`, `>`, `[`, `]`) in Markdown prose escaped cleanly without corrupting code fences.
  - *Negative cases:*
    - Requesting `pdf`, `html`, or `pptx` format (or `watch` action) with `engine = "typst"` fails cleanly with a message directing to `engine = "marp"`.
    - Referencing a raster image (`assets/photo.png` or `.webp`/`.jpg`) in a Typst deck fails `check`, `preview`, and `build` with a pure-vector error.
    - Generated SVG containing `data:image/png;base64,...` fails `build` and cleans up staging directory without corrupting an existing bundle.
    - `typst` or `svgo` timeout raises a clear `RuntimeError` and leaves no `.tmp` staging directory behind.
    - Path traversal in custom `.typ` theme or `--slidecast-dir` rejected with `ValueError`.

### Integration & Verification Gates
- Run `just -f Justfile test` (all 4 `unittest` suites, zero Docker required) and `-W error::ResourceWarning`.
- Run `just -f Justfile lint-self` and `python3 scripts/agentic-lint.py check --root . --strict`.

### Invariant Checks
- Host scripts (`presentation.py`, `deck_structure.py`, `md_to_typst.py`) import Python 3.11+ stdlib only.
- Typst engine strictly rejects raster asset references and `data:image/` embedded rasters in output SVGs.
- Every Typst `slidecast` output conforms to `slidecast.json` v1 (`slide_format = "svg"`) and passes `deepdive/common.py:load_slidecast_manifest()`.
- All `typst`, `mmdc`, and `svgo` subprocess calls enforce bounded timeouts and atomic directory replacement.

## 9. Open Questions

- **Non-blocking:** Exact pinned Typst release tag in `engines/typst/Dockerfile` (`ARG TYPST_VERSION`, e.g., `0.13.1`) — confirm latest stable Linux musl tarball naming (`typst-x86_64-unknown-linux-musl.tar.xz` / `typst-aarch64-unknown-linux-musl.tar.xz`) during Phase 3 implementation.

## Validation Record

- **Validated:** 2027-01-01 @ `6050d8b` (body `sha256:e31b9f963de4`)
- **Findings:** 2 critical, 4 warning, 1 note — all resolved
  - `critical` (#1): Plain `#metadata("<slide_id>")` does not emit page numbers in `typst query`; amended Sections 4.4 and 6 (Phase 2) to emit `#context metadata((id: "<slide_id>", page: here().page())) <slide-marker>` and query with `--field value`.
  - `critical` (#2): Verified against live SVGO v4 that `removeViewBox: false` is removed from `preset-default` (`viewBox` is preserved by default); amended Sections 4.4, 4.5, and 6 (Phase 2) to pin `svgo@^4.0.0` and use `plugins: ["preset-default", { name: "prefixIds", params: { prefix: "s01", delim: "-" } }]`.
  - `warning` (#3): Native `.typ` segments could bypass static raster/path checks; amended Sections 4.2 and 6 (Phase 2) to scan `#image("...")` calls outside raw blocks for `is_within_roots`, existence, and `.svg`-only extension.
  - `warning` (#4): Added `tools/presentation/engines/marp/runner.py` to Phase 1 "Files to touch" when moving `atomic_replace_dir()` into `deck_structure.py`.
  - `warning` (#5): Added engine-specific format validation in `presentation.py:cmd_init` (`{"slidecast"}` for `typst`) so invalid `--formats` fail immediately at `init`.
  - `warning` (#6): Specified integer page-number sorting for `typst compile` SVG/PNG outputs in Sections 4.4 and 6 (Phase 2).
  - `note` (#7): Clarified preserving `PRESENTATION_MARP_IMAGE` precedence in `Justfile:publish-presentation-image` when `engine == "marp"`.
