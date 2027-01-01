# Architecture Proposal: Slidecast Export, Dual Themes, and Localization Parity

> **Note:** This proposal follows the workflow defined in [PROPOSAL.md](../../PROPOSAL.md).

- **Author:** Alexey Sudachan & Antigravity
- **Created:** 2027-01-01
- **Status:** created

## 1. Summary

Extend `tools/presentation/` and `tools/deepdive/` to export portable, dual-theme (`light` and `dark`) **slidecast bundles** (`slidecast.json` schema v1) for both silent embedded presentations and narrated multi-language deep dives.
Add host-only structural parity validation (`presentation.py check-parity`) across localized decks (`ru`, `en`, `es`), add Spanish (`es`) default Kokoro voices to `deepdive.py init`, and document the `Article -> Presentation -> DeepDive` authoring workflow in `PRESENTATION.md` and `DEEPDIVE.md`.

## 2. Motivation

- `tools/presentation/presentation.py` and `tools/presentation/engines/marp/runner.py` currently compile only single-theme `pdf`, `html`, and `pptx` outputs into `docs/presentations/`. Consumer static sites with light and dark modes cannot embed dual-theme slide decks without manual duplicate manifests.
- `tools/deepdive/common.py` currently exports synchronized slides only by encoding pixels into a single-language H.264 `.mp4` (`assemble_video`). Encoding static slides into video degrades text clarity, locks audio/subtitles into one container, and prevents mid-playback language switching.
- Localized multi-language decks (`<slug>`, `<slug>-ru`, `<slug>-es`) have no automated structural parity check. Slide counts, slide IDs (`intro.md#1`), or chapters can silently drift across languages and break downstream slide-aligned language switching.
- `tools/deepdive/deepdive.py` (`default_voices_toml`) provides default voice presets for English and Russian but omits Spanish (`es`) even though `engines/kokoro/runner.py` already maps `"es": "es"` in `LANG_MAP`.
- Defining an engine-agnostic `slidecast.json` v1 contract now (supporting both `"webp"` from Marp and `"svg"` from future vector engines such as Typst) decouples `deepdive.py` and consumer blog importers from any specific presentation engine.

## 3. Current Architecture

- `tools/presentation/presentation.py` discovers engines under `tools/presentation/engines/<engine>/Dockerfile`, enforces `SUPPORTED_FORMATS = {"pdf", "html", "pptx"}`, and runs Docker containers via `run_engine_container()` with `--manifest`, `--repo-root`, `--cache-dir`, and `--output-dir`.
- `tools/presentation/engines/marp/runner.py` parses `Presentation.toml` (`PresentationConfig` with a single `theme: str`), stitches Markdown segments (`stitch_deck`, producing `SlideEntry` records and theme-matched Mermaid SVGs via `build_mermaid_config`), checks headless overflow (`action_check` -> `run_overflow_check`), renders preview PNGs plus `.cache/presentation/<doc>/slides/manifest.json` (`action_preview`), and writes outputs atomically (`action_build`) with inputs-hash caching (`build-state-<variant>.json`).
- `tools/presentation/engines/marp/Dockerfile` installs `chromium`, `python3`, fonts, `@marp-team/marp-cli`, `@mermaid-js/mermaid-cli`, and `puppeteer-core`. It does not install `cwebp`.
- `tools/deepdive/deepdive.py` enforces `SUPPORTED_FORMATS = {"mp3", "opus", "wav", "mp4"}`. When `"mp4"` is requested, `ensure_presentation_slides()` runs `presentation.py preview` to populate `.cache/presentation/<doc>/slides/manifest.json`.
- `tools/deepdive/common.py` parses speaker turns, pauses, and `<!-- slide: ... -->` cues (`load_script`, `lint_script`), synthesizes and caches mono 24 kHz PCM WAV clips, builds SRT subtitles (`build_srt_content`), and assembles audio (`assemble_audio`: `mp3`, `opus`, `wav`) or H.264 video (`assemble_video`).
- Both tool suites maintain zero-Docker stdlib unit tests in `tools/presentation/tests/test_presentation.py` and `tools/deepdive/tests/test_deepdive.py`.

```mermaid
flowchart TD
    PCLI["presentation.py"] --> MARP["engines/marp/runner.py"]
    MARP --> OUT_P["docs/presentations/*.pdf|html|pptx"]
    MARP --> CACHE_P[".cache/presentation/<doc>/slides/manifest.json + PNGs"]
    DCLI["deepdive.py"] -->|"ensure_presentation_slides"| PCLI
    DCLI --> DCOM["deepdive/common.py"]
    CACHE_P --> DCOM
    DCOM --> OUT_D["output/deepdives/<slug>.mp3|opus|wav|mp4"]
```

## 4. Proposed Changes

### 4.1 Portable Slidecast Bundle Contract (`slidecast.json` v1)

Define one engine-agnostic directory bundle contract shared by `presentation.py` (silent deck) and `deepdive.py` (narrated deep dive):

- **Output locations (gitignored under `output/`):**
  - Silent deck from `presentation.py build <doc> --formats slidecast`: `output/slidecasts/<doc>/` (or `<doc>-<variant>/` when `--variant` is set; overridable via `presentation.slidecast_output_dir` or `--slidecast-dir`, validated inside `repo_root`).
  - Narrated bundle from `deepdive.py build <slug> --formats slidecast`: `<output_dir>/<slug>.slidecast/` (default `output/deepdives/<slug>.slidecast/`). Keeping separate directories prevents `deepdive.py` from overwriting its own input bundle when `<slug> == <presentation>`.
- **Directory layout:**
  ```text
  <bundle-dir>/
  ├── slidecast.json
  ├── slides/
  │   ├── light/
  │   │   ├── 01.webp   # or 01.svg for vector engines
  │   │   └── 02.webp
  │   └── dark/
  │       ├── 01.webp
  │       └── 02.webp
  ├── audio.m4a         # narrated mode only (mono AAC, loudnorm, +faststart)
  └── subtitles.vtt     # narrated mode only (UTF-8 WebVTT with <v Speaker>)
  ```
- **Schema (`slidecast.json`):**
  ```json
  {
    "schema_version": 1,
    "id": "system-architecture-ru",
    "lang": "ru",
    "master": "system-architecture",
    "mode": "deck",
    "engine": "marp",
    "slide_format": "webp",
    "aspect_ratio": "16:9",
    "width": 1600,
    "height": 900,
    "themes": ["light", "dark"],
    "title": "...",
    "subtitle": "...",
    "author": "...",
    "date": "2027-01",
    "slides": [
      {
        "id": "title",
        "index": 1,
        "heading": "...",
        "chapter_index": 0,
        "notes": "...",
        "files": {
          "light": "slides/light/01.webp",
          "dark": "slides/dark/01.webp"
        }
      },
      {
        "id": "intro.md#1",
        "index": 2,
        "heading": "...",
        "chapter_index": 1,
        "notes": "Expanded speaker narration...",
        "files": {
          "light": "slides/light/02.webp",
          "dark": "slides/dark/02.webp"
        }
      }
    ],
    "chapters": [
      {
        "index": 1,
        "id": "intro.md",
        "title": "Overview",
        "slide_id": "intro.md#1"
      }
    ]
  }
  ```
- **Narrated extensions (`mode = "deepdive"`):**
  - `audio`: `{ "file": "audio.m4a", "codec": "aac", "sample_rate": 48000, "channels": 1, "duration_ms": 425120 }`.
  - `subtitles`: `{ "file": "subtitles.vtt", "format": "webvtt", "lang": "ru" }`.
  - `timeline`: ordered list of merged non-empty slide segments `[{ "start_ms": 0, "end_ms": 18420, "slide_id": "title", "chapter_index": 1 }, ...]`.
  - Each `chapters[]` entry adds `"start_ms"` and `"end_ms"` computed from `DeepDive` segment boundaries.
- **Stable slide IDs:** Derive slide ID deterministically from `SlideEntry`:
  - Auto title slide (`source_file == "Presentation.toml"`) -> `"title"`.
  - Auto section slide (`source_file.startswith("section:")`) -> `source_file` (for example `"section:intro.md"`).
  - Content slide -> `f"{source_file}#{local_slide}"` (for example `"intro.md#1"`).

### 4.2 Dual-Theme Configuration and Marp Slidecast Export

- **Manifest changes (`Presentation.toml`):**
  - Keep `presentation.theme` (default `"clean-light"`) backwards-compatible for `pdf`, `html`, and `pptx`.
  - Add optional `[themes]` table (`light = "clean-light"`, `dark = "technical-dark"` defaults) and optional `presentation.master = "<master-doc>"` string for localized decks.
  - Add `"slidecast"` to `SUPPORTED_FORMATS` in both `tools/presentation/presentation.py` and `tools/presentation/engines/marp/runner.py`.
- **CLI changes (`tools/presentation/presentation.py`):**
  - Add `--theme` (`choices=["default", "light", "dark", "all"]`, default `"default"`) to `check` and `preview`. When `--theme default` is used and `"slidecast"` is in `cfg.formats`, `check` and `preview` resolve to `"all"` (both `light` and `dark`); otherwise they use single `cfg.theme`.
  - Pass `--slidecast-dir /workspace/repo/output/slidecasts` (ensuring directory creation on host) in `run_engine_container()`.
  - Update `cmd_list()` to detect built `slidecast` bundles at `output/slidecasts/<doc>/slidecast.json` alongside `docs/presentations/<doc>.<ext>`.
- **Marp runner changes (`tools/presentation/engines/marp/runner.py` and `Dockerfile`):**
  - Add `webp` apt package to `tools/presentation/engines/marp/Dockerfile` so `cwebp` is available in PATH.
  - Refactor `resolve_theme_css()` to accept an explicit `theme_spec: str` argument and add `resolve_theme_variants(cfg, repo_root, selector)` returning `[("light", name, css), ("dark", name, css)]` or a single entry.
  - Add `extract_speaker_notes(slide_md: str) -> str` that collects HTML comments outside fenced code blocks while filtering out Marp directives (`_class`, `class`, `_paginate`, `paginate`, `header`, `footer`, `style`, `theme`, `backgroundColor`, `backgroundImage`, `color`, `size`, `headingDivider`, `math`, `marp`, and `mermaid-dry-run`).
  - In `action_check`: iterate over resolved themes so headless overflow checks validate both `light` and `dark` decks, prefixing theme name in diagnostics when checking multiple themes.
  - In `action_preview`: when multiple themes are selected, write `.cache/presentation/<doc>/slides-<theme>/` (`slides-light/`, `slides-dark/`) and keep single-theme `slides/` unchanged for existing workflows.
  - In `action_build` for `fmt == "slidecast"`:
    1. Render PNGs for both `light` and `dark` themes in temp cache dirs via `run_marp(..., fmt="png")`.
    2. Convert each PNG to WebP via `cwebp -quiet -q 90 -sharp_yuv` (falling back cleanly with clear error if `cwebp` is missing), read PNG dimensions from the PNG IHDR header (stdlib `struct.unpack`, zero PIL dependency), and stage into a temporary sibling directory `.slidecast-<doc>.tmp`.
    3. Write `slidecast.json` (`mode = "deck"`, `slide_format = "webp"`, `themes = ["light", "dark"]`, `slides`, `chapters`).
    4. Atomically swap staged directory into `output/slidecasts/<out_stem>/` (replace old dir cleanly with backup/rename rollback on error) and record `inputs_hash` (including both theme CSS files) in `build-state-<variant>.json`.

### 4.3 Host-Only Localization Parity Checker (`presentation.py check-parity`)

- Add `presentation.py check-parity <master> <localized...> [--project-root DIR] [--variant NAME] [--strict]`.
- Runs directly on the host using Python stdlib only (no Docker): loads each deck's `Presentation.toml`, resolves active segments, splits slides with `split_slides()`, and builds the ordered list of `(slide_id, chapter_index, segment_file)` tuples.
- Compares every localized deck against `<master>` and reports errors on:
  - Different enabled segment count or mismatched segment filename order.
  - Different `title_slide` or `section_slides` structural settings.
  - Different total slide count or any mismatched `slide_id` at index `i`.
  - Different chapter count.
- Emits a warning (error under `--strict`) if a localized deck omits `presentation.master` or sets `presentation.master` to a different doc name, or shares the same `presentation.lang` as `<master>`.
- Returns exit code `0` on full parity, `1` on mismatch, `2` on invalid CLI arguments.

### 4.4 Narrated Slidecast Export and Spanish Voices (`deepdive.py` and `deepdive/common.py`)

- **Formats and audio encoding:**
  - Add `"slidecast"` to `SUPPORTED_FORMATS` in `tools/deepdive/deepdive.py` and `tools/deepdive/common.py`.
  - Add `"m4a"` support in `assemble_audio()`: `-c:a aac -ar 48000 -ac 1 -b:a 96k -movflags +faststart -f ipod` (or `-f mp4`), preserving EBU R128 `loudnorm` and metadata tags.
- **WebVTT generator (`build_vtt_content` in `common.py`):**
  - Extract shared proportional 2-line cue splitting from `build_srt_content` into a helper `_iter_subtitle_cues(subtitles)` returning `(start, end, speaker, chunk_text)`.
  - Implement `format_vtt_timestamp(secs)` (`HH:MM:SS.mmm`) and `build_vtt_content(subtitles)` emitting `WEBVTT\n\n` followed by cues formatted with `<v Speaker>text` (escaping `<`, `>`, `&` in speaker/text safely).
- **Presentation slidecast synchronization:**
  - In `tools/deepdive/deepdive.py`: add `ensure_presentation_slidecast(project_root, presentation_name)` checking `output/slidecasts/<presentation>/slidecast.json` freshness against `docs/presentations/src/<presentation>/` and invoking `presentation.py build <presentation> --formats slidecast` when missing or stale. Call it in `cmd_build` and `cmd_preview` whenever `"slidecast"` is in requested formats.
  - In `tools/deepdive/common.py`:
    - Add `load_slidecast_manifest(repo_root, presentation_name)` reading `output/slidecasts/<presentation>/slidecast.json` and validating `schema_version == 1`, non-empty `slides`, and path containment for every theme slide file.
    - Add `resolve_slidecast_ref(ref, slides)` resolving `"title"`/`"cover"`, 1-based slide index, or exact stable `id` (`"intro.md#1"`, `"section:intro.md"`) to the slide's canonical `id`.
    - Track slide cues by `(slide_id, duration_secs)` during clip synthesis whenever `"slidecast"` is requested, independent of `"mp4"` PNG paths.
    - Add `assemble_slidecast(...)` writing `audio.m4a`, `subtitles.vtt`, copied `slides/<theme>/*` assets from the presentation bundle, and enriched `slidecast.json` (`mode = "deepdive"`, `audio`, `subtitles`, `timeline`, chapter `start_ms`/`end_ms`) into a temporary sibling directory and swapping atomically into `<output_dir>/<slug>.slidecast/` (or `.cache/deepdive/<slug>/preview<suffix>.slidecast/` for `preview`).
    - Update `compute_inputs_hash()` and `run_engine_pipeline()` build-state checks to handle directory outputs (`(out_path / "slidecast.json").is_file()`) and include the presentation bundle's `slidecast.json` + slide asset hashes.
    - Update `cmd_list()` in `deepdive.py` to recognize built `<slug>.slidecast/slidecast.json` directories.
- **Spanish Kokoro voices:**
  - Add `lang == "es"` branch in `default_voices_toml()` in `deepdive.py` (using Kokoro v1.0 Spanish voices `em_alex` and `ef_dora` at tuned speeds, for example `1.08` and `1.05`).

### 4.5 Workflow Documentation (`PRESENTATION.md`, `DEEPDIVE.md`, `skills/`)

- Document `[themes]`, `presentation.master`, `--theme light|dark|all`, `formats = ["slidecast"]`, `check-parity`, and the `slidecast.json` v1 contract in `PRESENTATION.md`.
- Document `formats = ["slidecast"]`, `output/deepdives/<slug>.slidecast/`, WebVTT output, and Spanish (`es`) Kokoro voice defaults in `DEEPDIVE.md`.
- Add a concise **Multilingual `Article -> Presentation -> DeepDive` Workflow** section defining the shared-structural-blueprint protocol:
  1. Author master deck (e.g., `<slug>-ru` or `<slug>`), verify with `presentation.py check --theme all` and visual preview.
  2. Adapt localized decks (`en`, `es`) preserving exact slide IDs and chapter count, run `presentation.py check-parity <master> <loc1> <loc2>`, then run dual-theme `check` and visual preview on each locale.
  3. Author language-native DeepDive dialogue scripts using the same `<!-- slide: ... -->` cues and export `--formats slidecast`.

```mermaid
flowchart LR
    PRES_M["Master Deck (ru)"] -->|"Adapt copy + check-parity"| PRES_L["Localized Decks (en, es)"]
    PRES_M -->|"build --formats slidecast"| SC_M["output/slidecasts/<doc>-ru/"]
    PRES_L -->|"build --formats slidecast"| SC_L["output/slidecasts/<doc>-en|es/"]
    SC_M -->|"deepdive build --formats slidecast"| DD_M["output/deepdives/<slug>-ru.slidecast/"]
    SC_L -->|"deepdive build --formats slidecast"| DD_L["output/deepdives/<slug>-en|es.slidecast/"]
```

## 5. Trade-offs

### Benefits
- **Engine-agnostic contract:** `slidecast.json` v1 supports both `"webp"` (Marp) and `"svg"` (future Typst engine) identically, so `deepdive.py` and blog importers require zero changes when Typst lands in the next proposal.
- **Zero host dependencies:** All host CLIs (`presentation.py`, `check-parity`, `deepdive.py`) remain pure Python 3.11+ stdlib.
- **Structural drift eliminated early:** `check-parity` runs locally in milliseconds without Docker, catching slide/chapter mismatches across `ru`/`en`/`es` before TTS synthesis.
- **Clean input/output separation:** Separate `output/slidecasts/` and `output/deepdives/<slug>.slidecast/` paths prevent self-overwrite and keep all binary bundles gitignored.

### Costs and Risks
- **Docker image rebuild required:** `presentation-marp` needs `apt install webp` (`cwebp`, ~200 KB) and `deepdive-kokoro`/`deepdive-piper` need the updated `common.py`. *Mitigation:* Existing GitHub Actions workflows (`.github/workflows/presentation-marp.yml`, `deepdive-engines.yml`) automatically rebuild on path changes; document `build-image` commands clearly.
- **Longer dual-theme checks:** Checking both `light` and `dark` in Marp runs headless Chromium twice. *Mitigation:* Support `--theme light` / `--theme dark` during rapid single-segment iteration and run `--theme all` before final build.
- **Directory atomic replacement nuance:** Unlike `os.replace()` on a single file, replacing an existing directory atomically on POSIX requires renaming the old directory aside, moving the new staged directory into place, and removing the backup (restoring backup on failure). *Mitigation:* Encapsulate in a small, unit-tested `atomic_replace_dir(staged_dir, target_dir)` helper shared/mirrored across both runners.

### Alternatives Considered
- **Single multi-language bundle directory assembled inside `agentic`:** Rejected because authors iterate and rebuild one language at a time; per-language bundles with a `master` pointer and `check-parity` stay composable for single-language and multi-language consumers alike.
- **Using Pillow (`PIL`) for PNG-to-WebP conversion in `presentation-marp`:** Rejected because `presentation-marp` is a Node + Debian slim image without `pip`/Python build headers; `apt-get install webp` provides `cwebp` cleanly with minimal size and fast CLI execution.
- **Replacing `.cache/presentation/<doc>/slides/manifest.json` with `slidecast.json` for `mp4`:** Rejected to preserve full backwards compatibility with existing `mp4` builds and preview PNG workflows.

## 6. Implementation Plan

Execute this proposal through the Planning and Execution Workflow (`WORKFLOW.md`) using the **Standard** plan tier in `project/PLAN_slidecast_export_and_dual_themes.md` (this change introduces a new public cross-tool JSON schema and modifies CLI/Docker contracts).

### Phase 1 — Presentation Dual-Theme Config, Speaker Notes, and `check-parity`
- **Goal:** Support `[themes]`, `presentation.master`, `--theme`, speaker note extraction, and host-only `check-parity` without requiring Docker changes yet.
- **Files to touch:**
  - `tools/presentation/presentation.py`
  - `tools/presentation/engines/marp/runner.py`
  - `tools/presentation/tests/test_presentation.py`
- **Approach:**
  1. Add `master: str = ""` and `themes: dict[str, str]` to `PresentationConfig` in `parse_manifest()` with defaults `{"light": "clean-light", "dark": "technical-dark"}`. Add `"slidecast"` to `SUPPORTED_FORMATS` in both files.
  2. Refactor `resolve_theme_css()` to take `theme_spec: str` and add `resolve_theme_variants(cfg, repo_root, selector)`.
  3. Implement `slide_id_for_entry(entry: SlideEntry) -> str` and `extract_speaker_notes(slide_md: str) -> str` (stripping fenced blocks first, extracting `<!-- ... -->`, and ignoring Marp directive comments).
  4. Update `action_check()` and `action_preview()` to iterate over resolved theme variants when `--theme` is `all` (or `default` with `"slidecast"` in formats).
  5. Add `cmd_check_parity()` in `presentation.py` reusing `parse_manifest()`, `resolve_active_segments()`, `strip_yaml_frontmatter()`, and `split_slides()` (importable directly from `engines/marp/runner.py` or a small shared helper `tools/presentation/deck_structure.py` so future engines like Typst share the exact same parser without importing Marp!). Prefer creating `tools/presentation/deck_structure.py` (stdlib only) for slide splitting, note extraction, and parity inspection.
- **Tips and hints:**
  - Keep `deck_structure.py` pure stdlib so `presentation.py check-parity` and `engines/marp/runner.py` can both import it cleanly (`COPY` it into `engines/marp/Dockerfile` too, or keep runner self-contained inside Docker by updating build context to `tools/presentation/` like `deepdive.py` already does!). Check `presentation.py:cmd_build_image` — currently Docker build context is `eng.dockerfile_dir`; either keep `marp/runner.py` self-contained or switch build context carefully (also check `.github/workflows/presentation-marp.yml`!). Checking `.github/workflows/presentation-marp.yml` first avoids breaking GHCR CI builds.
- **References:**
  - `tools/presentation/presentation.py` (`cmd_check`, `cmd_preview`, `cmd_build`, `cmd_build_image`)
  - `tools/presentation/engines/marp/runner.py` (`parse_manifest`, `resolve_theme_css`, `stitch_deck`, `action_check`, `action_preview`)
  - `.github/workflows/presentation-marp.yml`

### Phase 2 — Marp `slidecast` Export and `cwebp` Support
- **Goal:** Enable `presentation.py build <doc> --formats slidecast` producing dual-theme WebP slides and `slidecast.json` v1 in `output/slidecasts/<doc>/`.
- **Files to touch:**
  - `tools/presentation/engines/marp/Dockerfile`
  - `tools/presentation/engines/marp/runner.py`
  - `tools/presentation/presentation.py`
  - `tools/presentation/tests/test_presentation.py`
- **Approach:**
  1. Add `webp` to `apt-get install` in `tools/presentation/engines/marp/Dockerfile`.
  2. Add `--slidecast-dir` CLI arg to `marp/runner.py` (default `/workspace/repo/output/slidecasts`) and pass it from `presentation.py:run_engine_container()`.
  3. Add helpers in `marp/runner.py`: `png_dimensions(path)` (reads bytes 16..24 of PNG IHDR with `struct.unpack(">II", ...)`), `convert_png_to_webp(src_png, dst_webp)` (invokes `cwebp -quiet -q 90 -sharp_yuv`), `build_chapters(selected_segments, slides)`, and `atomic_replace_dir(staged_dir, target_dir)`.
  4. Extend `action_build()` to handle `fmt == "slidecast"`: compute `inputs_hash` covering both `light` and `dark` theme CSS files, check `(out_dir / "slidecast.json").is_file()` for up-to-date skipping, render both themes to PNG -> WebP, write `slidecast.json`, and swap atomically.
  5. Update `cmd_list()` in `presentation.py` to report built `slidecast` bundles.
- **Tips and hints:**
  - Validate `--slidecast-dir` containment inside `repo_root` via `is_within_roots()`.
  - Ensure `cwebp` failure cleans up the staging temp directory in a `finally` block.
- **References:**
  - `tools/presentation/engines/marp/runner.py` (`compute_inputs_hash`, `run_marp`, `action_build`)
  - `tools/presentation/engines/marp/Dockerfile`

### Phase 3 — DeepDive `slidecast` Export, WebVTT, AAC, and Spanish Voices
- **Goal:** Enable `deepdive.py build <slug> --formats slidecast` and `preview --formats slidecast` producing `<output_dir>/<slug>.slidecast/` with `audio.m4a`, `subtitles.vtt`, dual-theme slides, and `slide_id`-keyed `timeline[]`.
- **Files to touch:**
  - `tools/deepdive/deepdive.py`
  - `tools/deepdive/common.py`
  - `tools/deepdive/tests/test_deepdive.py`
- **Approach:**
  1. Add `"slidecast"` to `SUPPORTED_FORMATS` in both files and add `"es"` Kokoro voice defaults (`em_alex`, `ef_dora`) to `default_voices_toml()` in `deepdive.py`.
  2. Add `ensure_presentation_slidecast(project_root, presentation_name)` in `deepdive.py` checking `output/slidecasts/<presentation>/slidecast.json` mtime against `docs/presentations/src/<presentation>/` and invoking `presentation.py build <presentation> --formats slidecast` when missing/stale. Trigger in `cmd_build` and `cmd_preview` when `"slidecast"` is requested.
  3. In `common.py`:
     - Factor `_iter_subtitle_cues(subtitles)` out of `build_srt_content()` and implement `format_vtt_timestamp()` + `build_vtt_content()`.
     - Add `"m4a"` branch to `assemble_audio()` (`-c:a aac -ar 48000 -ac 1 -b:a 96k -movflags +faststart -f ipod`).
     - Add `load_slidecast_manifest()`, `resolve_slidecast_ref()`, `merge_consecutive_slide_id_cues()`, `atomic_replace_dir()`, and `assemble_slidecast()`.
     - Update `lint_script()` to require `deepdive.presentation` when `"slidecast"` is in `cfg.formats` and validate `<!-- slide: ... -->` references against either `.cache/presentation/.../manifest.json` or `output/slidecasts/.../slidecast.json`.
     - Update `run_engine_pipeline()` to track `slide_id_cues: list[tuple[str, float]]` when `"slidecast"` is requested, compute `slidecast_hash`, check `(out_path / "slidecast.json").is_file()` for up-to-date detection, and invoke `assemble_slidecast()`.
  4. Update `cmd_list()` in `deepdive.py` to detect `<slug>.slidecast/slidecast.json`.
- **Tips and hints:**
  - Validate that every relative slide path inside the source `slidecast.json` resolves strictly inside the source bundle directory (`is_within_roots`) before copying files into the narrated bundle.
  - Ensure `timeline[]` merges consecutive identical `slide_id` durations (just like `merge_consecutive_slide_cues`) and uses integer milliseconds whose final `end_ms` matches `audio.duration_ms` without negative or zero-length intervals.
- **References:**
  - `tools/deepdive/deepdive.py` (`ensure_presentation_slides`, `default_voices_toml`, `cmd_build`, `cmd_preview`)
  - `tools/deepdive/common.py` (`build_srt_content`, `assemble_audio`, `load_slides_manifest`, `resolve_slide_ref`, `run_engine_pipeline`)

### Phase 4 — Documentation and Verification
- **Goal:** Document dual themes, `slidecast.json` v1, `check-parity`, and the 3-language workflow, and verify all test and lint gates.
- **Files to touch:**
  - `PRESENTATION.md`
  - `DEEPDIVE.md`
  - `skills/presentation/SKILL.md` (if description needs updating for `slidecast` / dual themes)
  - `skills/deepdive/SKILL.md` (if description needs updating for `slidecast`)
- **Approach:**
  1. Update `PRESENTATION.md` with `[themes]`, `master`, `--theme`, `formats = ["slidecast"]`, `check-parity`, and the `slidecast.json` v1 schema reference.
  2. Update `DEEPDIVE.md` with `formats = ["slidecast"]`, Spanish Kokoro defaults, and the `Article -> Presentation -> DeepDive` 3-language workflow.
  3. Run `just -f Justfile test`, `just -f Justfile lint-self`, and `python3 scripts/agentic-lint.py check --root . --strict`.
- **References:**
  - `docs/NOTES.md` (verification commands and self-hosting rules)
  - `STYLE.md` (zero links to `docs/proposals/`)

## 7. Implementation Guidance

### Approach Rationale
- **Why one `slidecast.json` v1 schema for both silent and narrated modes:** Consumer blogs (such as SysNotes) can implement a single importer (`upload-slidecast`) and a single Web Component player that switches seamlessly between silent deck navigation and audio-synchronized deep-dive playback based on `mode` and the presence of `audio`/`timeline`.
- **Why stable `slide_id` keys instead of frame timestamps or filenames:** Speech duration differs by 15–30% across Russian, English, and Spanish. Keying `timeline[]` by stable `slide_id` (`title`, `intro.md#1`) and enforcing 1:1 parity via `check-parity` lets a browser player switch languages mid-playback by jumping to the same active slide.
- **Why keep host CLIs 100% stdlib:** `docs/NOTES.md` mandates zero third-party Python dependencies on the host. Reading PNG dimensions via `struct` and running `cwebp`/`ffmpeg` inside existing engine containers preserves zero-setup host execution.

### Prerequisites
- Understand how `tools/presentation/presentation.py` and `tools/deepdive/deepdive.py` invoke Docker containers (`--user uid:gid`, `-v <project_root>:/workspace/repo`, `-e HOME=/tmp`, `--timeout`).
- Understand `marp/runner.py`'s slide splitting (`split_slides`), Mermaid caching (`build_mermaid_config` switches light/dark automatically when `[mermaid] theme = "auto"`), and `build-state-*.json` invalidation.
- Understand `deepdive/common.py`'s per-line WAV cache, `run_engine_pipeline()`, and `unittest` fake-command patterns in `tools/presentation/tests/test_presentation.py` and `tools/deepdive/tests/test_deepdive.py`.

### Tips and Hints
- Keep Marp Docker build context compatibility intact when adding any shared Python helper: verify `.github/workflows/presentation-marp.yml` before modifying `presentation.py:cmd_build_image` or `engines/marp/Dockerfile`.
- Use `PYTHONDONTWRITEBYTECODE=1` via `just -f Justfile test` so test runs never dirty the working tree.
- In `extract_speaker_notes()`, strip fenced code blocks before scanning `<!-- ... -->` so HTML comments inside code examples never leak into speaker notes.
- Escape XML/VTT special characters (`&`, `<`, `>`) in `build_vtt_content()` before wrapping the speaker name in `<v Speaker>`.
- Never link to `docs/proposals/` from `PRESENTATION.md`, `DEEPDIVE.md`, or `docs/ARCHITECTURE.md` (enforced by `agentic-lint.py`).

### Reference Material
- `docs/ARCHITECTURE.md` — System map, Docker trust boundaries, and invariants of `agentic/`.
- `docs/NOTES.md` — Python 3.11+ stdlib-only rule, test commands, and `master` branch convention.
- `lang/python/PYTHON_ARCHITECT.md` — Subprocess safety, path containment, atomic writes, and typed contract rules.
- `tools/presentation/presentation.py` — Host presentation CLI and container runner.
- `tools/presentation/engines/marp/runner.py` — Manifest parser, deck stitcher, theme resolver, overflow check, and build state.
- `tools/deepdive/deepdive.py` and `tools/deepdive/common.py` — DeepDive CLI, slide manifest loader, subtitle builder, and audio/video pipeline.
- `.github/workflows/presentation-marp.yml` and `.github/workflows/deepdive-engines.yml` — GHCR image build triggers and Docker contexts.

## 8. Testing Strategy

### Unit Tests (No Docker Required)
- **`tools/presentation/tests/test_presentation.py`:**
  - *Happy path:* Parsing `[themes]` and `master` in `Presentation.toml`; resolving `light`, `dark`, and `all` theme variants; extracting speaker notes while stripping Marp directives and ignoring fenced code comments; reading PNG dimensions via `png_dimensions()`; building a dual-theme `slidecast` bundle with faked `marp` and `cwebp` binaries and validating `slidecast.json` v1 schema, chapters, and up-to-date skip on repeat build; `check-parity` returning exit code `0` for aligned `ru`/`en`/`es` decks.
  - *Edge cases:* Custom CSS theme paths inside `[themes]`; single-slide deck with `title_slide = false`; slide without speaker notes (`notes == ""`); `--variant` slidecast output naming (`<doc>-<variant>`).
  - *Negative cases:* `check-parity` failing (exit `1`) on mismatched slide count, reordered segment filenames, or divergent `title_slide`/`section_slides`; `--strict` failing when `master` field is missing or `lang` equals master's `lang`; path traversal in `slidecast_output_dir` or custom theme CSS rejected; missing `cwebp` failing cleanly without leaving partial output directory.
- **`tools/deepdive/tests/test_deepdive.py`:**
  - *Happy path:* `build_vtt_content()` formatting `WEBVTT`, timestamps, `<v Speaker>` tags, and multi-cue wrapping; `resolve_slidecast_ref()` matching `"title"`, numeric index, and `"intro.md#1"`; end-to-end `run_engine_pipeline(..., formats_override=["slidecast"])` with fake `synthesize_fn` and fake `ffmpeg` verifying `audio.m4a`, `subtitles.vtt`, copied `slides/light/*` and `slides/dark/*`, `timeline[]` durations/IDs, chapter timestamps, and up-to-date skip; `default_voices_toml("kokoro", "es")` returning valid Spanish voices.
  - *Edge cases:* Consecutive turns on the same slide merged into one `timeline[]` entry; special characters (`<`, `>`, `&`) escaped in WebVTT text; `preview --formats slidecast` writing to `.cache/deepdive/<slug>/`.
  - *Negative cases:* `"slidecast"` without `deepdive.presentation` rejected in `lint_script()` and `run_engine_pipeline()`; invalid `<!-- slide: missing.md#9 -->` rejected before TTS synthesis; path traversal inside source `slidecast.json` `files` paths rejected; broken `ffmpeg` cleaning up staging dir without corrupting an existing bundle.

### Integration & Verification Gates
- Run `just -f Justfile test` (all 4 `unittest` suites, zero Docker required).
- Run `just -f Justfile lint-self` (`scripts/agentic-lint.py check --self --strict`).
- Run `python3 scripts/agentic-lint.py check --root . --strict`.
- Optional manual Docker smoke test after rebuilding images: build a 2-slide dual-theme Marp deck (`--formats slidecast`) and a 2-turn DeepDive (`--formats slidecast`) and inspect `slidecast.json`, `.webp` files, `audio.m4a` streams via `ffprobe`, and `subtitles.vtt`.

### Invariant Checks
- Host scripts (`presentation.py`, `deepdive.py`, `common.py`) import Python 3.11+ stdlib only.
- Every path resolved from `Presentation.toml`, `DeepDive.toml`, or `slidecast.json` stays contained inside `repo_root` / source bundle dir (`is_within_roots`).
- Silent and narrated slidecast bundles write atomically and never collide on disk even when `<slug> == <presentation>`.
- `slidecast.json` `timeline[]` entries reference only valid `slides[].id` values with monotonically non-decreasing `start_ms < end_ms`.

## 9. Open Questions

- **Non-blocking:** Exact `cwebp` encoding preset (`-q 90 -sharp_yuv` lossy vs. `-near_lossless 60` for ultra-crisp UI text) — benchmark file size vs. visual sharpness on a real Marp code/diagram slide during Phase 2 implementation.
- **Non-blocking:** Whether `agentic/Justfile` should add convenience targets or keep `build-presentation-image` / `build-deepdive-image` as-is (existing targets already cover rebuilding `marp`, `kokoro`, and `piper`).
