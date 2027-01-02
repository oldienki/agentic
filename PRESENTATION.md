# PRESENTATION.md — Technical Presentation Authoring & Build Guide

This document defines the workflow, structure, design guidelines, and CLI tooling for creating and maintaining presentations in `docs/presentations/`.

## Operating Model

* **Source of truth:** Every presentation lives as plain-text Markdown segments and a `Presentation.toml` manifest under `docs/presentations/src/<doc-name>/`.
* **Read-only outputs:** Compiled document artifacts (`pdf`, standalone single-file dynamic `html`, read-only `pptx`) are written to `docs/presentations/<doc-name>.<ext>`. Portable dual-theme slidecast bundles (`slidecast`) are written to `output/slidecasts/<doc-name>/` (gitignored). All edits happen in source files, never in compiled outputs.
* **Git tracking:** Both sources (`docs/presentations/src/<doc-name>/`) and final compiled document outputs (`docs/presentations/<doc-name>.<ext>`) are committed to Git. Ephemeral caches, stitched Markdown, Mermaid SVGs, slide preview PNGs, and `output/slidecasts/` binary bundles stay gitignored.
* **Pluggable engines:** Each presentation declares its rendering engine in `Presentation.toml`:
  * `engine = "marp"` (default) — HTML/CSS + Chromium renderer supporting `pdf`, standalone `html`, `pptx`, `watch`, raster assets (`.png`/`.jpg`/`.webp`), and dual-theme WebP `slidecast` bundles.
  * `engine = "typst"` — lightweight renderer dedicated strictly to dual-theme `slidecast` bundles (defaults to `slide_format = "html"` semantic HTML + inline SVGO-optimized SVG Mermaid diagrams with CSS `cqw` scaling for Markdown decks, or `slide_format = "svg"` for native `.typ` segments and `--slidecast-format svg`, plus deterministic `typst query` overflow detection and PNG `preview`). Supports shared `.md` segments and native `.typ` segments (`// ---` slide divider). Rejects raster images and `pdf`/`html`/`pptx`/`watch` (use `engine = "marp"` when raster images or PDF/HTML/PPTX are needed).
* **Visual verification is mandatory:** An agent must never ship a deck after checking Markdown alone. Render preview PNGs and inspect them visually alongside headless overflow checks.

---

## Directory Layout

```text
docs/presentations/
├── themes/                        # Optional project-level custom CSS themes
├── src/
│   └── <doc-name>/
│       ├── Presentation.toml      # Metadata, engine, formats, segment order, variants
│       ├── intro.md               # Segment covering one topic or scenario (1..N slides)
│       ├── packet-flow.md         # Segment covering a step-by-step scenario
│       └── assets/                # Local PNG/JPG/SVG images used by this deck
├── <doc-name>.pdf                 # Final read-only output (tracked in Git)
└── <doc-name>.html                # Standalone single-file HTML (inlined assets, tracked in Git)

output/slidecasts/                 # Gitignored portable dual-theme slidecast bundles
└── <doc-name>/
    ├── slidecast.json             # Schema v1 manifest (slides, chapters, speaker notes)
    └── slides/
        ├── light/01.webp ...      # Light-theme rendered slides (or .svg for vector engines)
        └── dark/01.webp ...       # Dark-theme rendered slides (or .svg for vector engines)

.cache/presentation/               # Gitignored ephemeral build artifacts & PNG previews
├── mermaid/<hash>.svg             # Content-addressed Mermaid SVG cache
└── <doc-name>/
    ├── slides/slide.001.png ...   # Slide preview PNGs for visual inspection
    └── build-state-default.json   # Input SHA256 hash to prevent no-op PDF diffs
```

### Naming & Language Rules

* **Default language:** Write presentations in **English** (`lang = "en"`) unless the user explicitly requests another language.
* **Localized decks:** Append a `-<lang>` suffix (ISO 639-1 code, such as `-ru`, `-de`, `-es`) to `<doc-name>` for non-English presentations — for example, `system-architecture` (English) and `system-architecture-ru` (Russian). Both the source folder (`docs/presentations/src/<doc-name>-<lang>/`) and compiled outputs (`docs/presentations/<doc-name>-<lang>.<ext>`) keep this suffix.
* Use short, readable `kebab-case` names for `<doc-name>` (for example, `system-architecture`, `request-flow`, `request-flow-ru`).
* Name segment files by topic/scenario (`intro.md`, `policy-eval.md`, `benchmarks.md`) rather than numeric prefixes — `Presentation.toml` defines segment order, so reordering never requires renaming files.
* Keep ready images inside `docs/presentations/src/<doc-name>/assets/` and reference them with relative paths (`assets/topology.png`).

---

## `Presentation.toml` Reference

```toml
[presentation]
title = "Service Architecture Overview"
subtitle = "Request processing & policy evaluation pipeline"
author = "Engineering Team"
date = "2026-12"                   # Optional static label (avoid volatile timestamps)
lang = "en"                        # Default "en"; non-English decks use `<doc-name>-<lang>`
master = ""                        # Optional: master deck name for localized parity checks (e.g. "system-architecture")
engine = "marp"                    # "marp" (pdf/html/pptx/webp slidecast) or "typst" (pure-vector SVG slidecast)
theme = "technical-dark"           # Primary theme for pdf/html/pptx: "clean-light", "technical-dark", or .css
aspect_ratio = "16:9"              # "16:9" or "4:3"
formats = ["pdf", "html"]          # One or more of: "pdf", "html", "pptx", "slidecast"
paginate = true
footer = "Service Architecture"
header = ""                        # Optional top header
title_slide = true                 # Auto-generate cover slide from metadata
section_slides = false             # Auto-insert divider slide before each segment with `title`

[themes]                           # Dual-theme pair used by `slidecast` and `--theme light|dark|all`
light = "clean-light"
dark = "technical-dark"

[mermaid]
theme = "auto"                     # "auto" matches light/dark theme; or "default", "neutral", "dark", "forest"

[engine.marp]
html = true                        # Enable layout helper divs (.two-cols, .callout, .badge)
# math = "mathjax"                 # Optional math rendering

[lint]                             # Optional density thresholds (warnings)
max_words = 110
max_bullets = 7
max_code_lines = 18

[[segments]]
file = "intro.md"
title = "Overview"

[[segments]]
file = "packet-flow.md"
title = "Packet Flow"

[[segments]]
file = "appendix.md"
title = "Appendix"
enabled = false                    # Toggle optional/draft segments without deleting files

# Optional variants (build with `--variant short` -> docs/presentations/<doc-name>-short.<ext>)
[variants.short]
segments = ["intro.md", "packet-flow.md"]
```

---

## Segment Authoring & Built-in Layouts

Segments are standard Markdown files split into slides by standalone `---` lines (separators inside fenced code blocks are ignored). Do **not** put Marp YAML frontmatter inside segments — `Presentation.toml` controls deck metadata so segments remain engine-neutral.

### Built-in Marp Themes

* `clean-light` — crisp light theme suited for documentation, printing, and bright rooms.
* `technical-dark` — high-contrast dark theme suited for engineering deep-dives and screen sharing.

Both themes include Cyrillic-complete fonts (`Inter`, `Noto Sans`, `JetBrains Mono`) and share the same layout helpers:

| Helper | How to Use | Purpose |
| :--- | :--- | :--- |
| Slide cover | `<!-- _class: lead -->` | Centered hero/title slide (used automatically when `title_slide = true`) |
| Section divider | `<!-- _class: section -->` | Full-color section transition slide |
| Compact slide | `<!-- _class: compact -->` | Slightly tighter typography for dense tables or multi-box diagrams |
| Two equal columns | `<div class="two-cols"><div>...</div><div>...</div></div>` | Side-by-side comparison or text + diagram |
| Wide left / right | `<div class="two-cols-wide-left">` / `<div class="two-cols-wide-right">` | 60/40 or 40/60 split |
| Callout box | `<div class="callout">...</div>` (variants: `.ok`, `.warn`, `.err`) | Highlighted takeaway, invariant, or risk |
| Step badge | `<span class="badge">Scenario • Step 2 / 4</span>` | Progress indicator for multi-slide scenarios |
| Caption | `<div class="caption">...</div>` | Subtle label below an image or diagram |

### Diagrams (Mermaid & Ready Images)

* Write diagrams inline as fenced ```` ```mermaid ```` blocks inside any segment. During build, the runner renders each block to a theme-matched, Cyrillic-safe SVG cached by SHA256 in `.cache/presentation/mermaid/`.
* For ready images, place files in `docs/presentations/src/<doc-name>/assets/` and link via `![alt](assets/diagram.png)` or `<img src="assets/diagram.png" />`.
* When building `html`, all local images and rendered Mermaid SVGs are automatically inlined as data URIs so `docs/presentations/<doc-name>.html` is a single self-contained file.

### Step-by-Step Scenario Pattern

A segment often walks through one multi-step scenario across 3–5 slides. Keep visual continuity across steps:
1. Add a step badge at the top (`<span class="badge">Scenario • Step 2 / 4</span>`).
2. Keep the same Mermaid graph topology across consecutive slides and highlight the active node/edge using `classDef active`:
   ```mermaid
   flowchart LR
       A[Ingress] --> B[Classifier] --> C[Policy] --> D[Verdict]
       classDef active fill:#1d5fd6,color:#ffffff,stroke:#0f2752,stroke-width:2px;
       class B active;
   ```
3. State clearly in 2–3 concise bullets (or a `.callout`) what changes at this step, and put full narrative explanation in speaker notes (`<!-- ... -->`).

---

## Authoring Workflow (Phases 0–5)

### Phase 0: Environment Readiness

Verify that the host CLI works and the required engine Docker image is built locally:

```bash
python3 agentic/tools/presentation/presentation.py list
docker image inspect ghcr.io/oldienki/presentation-marp:latest >/dev/null 2>&1 \
  || python3 agentic/tools/presentation/presentation.py build-image --engine marp
```

### Phase 1: Audience, Goal & Storyboard

Before drafting slides, establish and confirm with the user:
1. **Audience & goal:** Who will view the deck (engineers, reviewers, stakeholders), what language (default **English**; use `<doc-name>-<lang>` for localized decks), and what decision or mental model should they leave with?
2. **Target formats & theme:** `pdf`, standalone `html`, or both; `clean-light` vs `technical-dark`.
3. **Storyboard:** Propose the ordered list of segments (`Presentation.toml`) with 1-line summary and estimated slide count per segment. Wait for alignment before writing full slides.

### Phase 2: Codebase & Documentation Grounding

Every technical claim, architecture diagram, command, config key, and metric must match the actual codebase and technical docs:
* Verify real behavior in source code and `docs/` rather than relying on memory or assumptions.
* Follow [STYLE.md](STYLE.md) reference rules: never link to temporary proposals (`docs/proposals/` or `docs/proposals/done/`); state needed facts directly or cite commit hashes.

### Phase 3: Segment-by-Segment Authoring

Initialize the scaffold if creating a new deck:

```bash
python3 agentic/tools/presentation/presentation.py init <doc-name> \
  --title "<Title>" \
  --lang en \
  --theme technical-dark \
  --formats pdf,html
# For a localized deck (e.g. Russian), append `-<lang>` to `<doc-name>`:
# python3 agentic/tools/presentation/presentation.py init <doc-name>-ru --lang ru ...
```

Author one segment at a time following strict slide hygiene:
* **One core idea per slide.** If a slide tries to prove two points, split it into two slides.
* **Slide = visual anchor, notes = narration.** Keep visible text concise (target <= 60–90 words, <= 5–7 bullets, <= 15 lines of code). Put detailed talking points, edge cases, and presenter phrasing into speaker notes (`<!-- ... -->`), which appear in HTML presenter mode (`P` key).
* **Visual variety.** Avoid more than two consecutive plain bullet slides. Alternate diagrams, two-column splits, tables, short code snippets, and callouts.
* **Readable Mermaid graphs.** Prefer 4–8 nodes per diagram with concise labels; split complex architectures across multiple steps or zoom-in slides.
* **Show command outputs, not bare invocations.** Whenever a command demonstrates the core idea of a slide, include a realistic (trimmed if needed) example of its actual output grounded in the codebase or a live run, so the reader knows what to expect and what fields matter.
* **Show real dialogues for skills and agent workflows.** When a presentation covers AI skills or agent-driven execution, include a concrete user–agent dialogue transcript (ideally captured from a real run of the example, trimmed to the key turns and tool outcomes) so the audience sees how the interaction actually unfolds.
* **Respect HTML blocks.** When placing Markdown inside `<div class="two-cols"><div>...</div></div>`, leave blank lines around Markdown lists/headings or use concise HTML tags so CommonMark parses them cleanly.

### Phase 4: Check & Visual Verification Loop

Run automated validation (manifest, missing/unused assets, density budgets, headless Chromium overflow and broken-image checks):

```bash
python3 agentic/tools/presentation/presentation.py check <doc-name>
```

Render PNG slide previews (use `--segment <file.md>` for fast single-segment iteration):

```bash
python3 agentic/tools/presentation/presentation.py preview <doc-name>
# Or for a single edited segment:
python3 agentic/tools/presentation/presentation.py preview <doc-name> --segment packet-flow.md
```

**Inspect every new or modified slide PNG visually** using your file-reading tool:
* Check for text crowding, awkward line wraps, tiny/unreadable Mermaid labels, footer overlap, or imbalanced whitespace.
* Fix issues in the segment `.md` (simplify wording, split a slide, switch to `two-cols`, or add `<!-- _class: compact -->`), then re-run `check` and `preview` until every slide is clean.

### Phase 5: Final Build & Output Verification

Build the final read-only artifacts into `docs/presentations/<doc-name>.<ext>`:

```bash
python3 agentic/tools/presentation/presentation.py build <doc-name>
```

Verify:
1. `check <doc-name>` exits with `0` errors.
2. Every format listed in `Presentation.toml` exists at `docs/presentations/<doc-name>.<ext>` and is non-empty.
3. Re-running `build <doc-name>` without edits prints `[up-to-date]` (ensuring clean Git diffs).

---

## Portable Slidecast Export & Multilingual Parity (`Article -> Presentation -> DeepDive`)

When `"slidecast"` is included in `presentation.formats` (or passed via `build --formats slidecast`), `presentation.py` builds a dual-theme (`light` and `dark`) bundle under `output/slidecasts/<doc-name>/` containing `slidecast.json` (`schema_version = 1`) and `slides/{light,dark}/01.webp ...`:

* **Dual-theme verification:** `check` and `preview` default to `--theme all` when `"slidecast"` is enabled (validating overflow in both `light` and `dark` themes while keeping `.cache/presentation/<doc>/slides/manifest.json` synced to the primary theme). Use `--theme light` or `--theme dark` during rapid single-segment iteration.
* **Speaker notes & stable IDs:** `slidecast.json` assigns deterministic IDs (`title`, `section:<segment>`, `<segment>#<n>`) and extracts human speaker notes from HTML comments while stripping Marp directives and ignoring comments inside fenced code blocks.
* **Pure-vector Typst engine (`engine = "typst"`):** Initialize with `presentation.py init <doc> --engine typst` (defaults to `formats = ["slidecast"]` with `[themes]`). Write shared `.md` segments or native `.typ` segments (separated by `// ---` with `// note: ...` speaker notes). Only `.svg` assets and Mermaid diagrams are allowed; `typst` rejects raster assets and embedded `data:image/` payloads and checks slide overflow deterministically via `typst query`.
* **3-language structural blueprint (`ru` / `en` / `es`):** Author one master deck first, then adapt localized decks natively per language with `presentation.master = "<master-doc>"` while keeping identical segment filenames, slide counts, slide IDs, and chapter counts. Verify 1:1 structural parity on the host (zero Docker; supports both `.md` and `.typ` segments) before building:
  ```bash
  python3 agentic/tools/presentation/presentation.py check-parity <master> <loc-1> <loc-2> --strict
  ```
* **Single-file multi-language packing & standalone HTML previewer:** Merge 1–3 built slidecast bundles into one portable `slidecast-pack` v1 JSON file (`<name>.slidecast.json`) plus a zero-server `<name>.preview.html` viewer (works directly over `file://` in Blog `736px`, Presentation, and Grid layouts with `#lang=...&theme=...&layout=...&slide=...` URL state for human and AI visual QA):
  ```bash
  python3 agentic/tools/presentation/presentation.py pack <master> <loc-1> <loc-2> --name <pack-id>
  ```

---

## CLI Quick Reference

All commands run from the host project root using `python3 agentic/tools/presentation/presentation.py`:

| Command | Description |
| :--- | :--- |
| `build-image [--engine marp\|typst\|all]` | Build engine Docker image(s) locally |
| `init <doc-name> [options]` | Scaffold `docs/presentations/src/<doc-name>/` with `Presentation.toml` and starter segments |
| `list` | List all presentations, engines, formats, and built artifact status |
| `check <doc-name> [--segment f] [--variant v] [--theme default\|light\|dark\|all] [--static-only] [--strict]` | Validate TOML, assets, density budgets, and Chromium slide overflow |
| `check-parity <master> <loc...> [--variant v] [--strict]` | Verify 1:1 slide ID, segment, and chapter parity across localized decks (host-only, no Docker) |
| `preview <doc-name> [--segment f] [--variant v] [--theme default\|light\|dark\|all]` | Render slide PNGs into `.cache/presentation/<doc-name>/` |
| `build <doc-name> [--variant v] [--formats pdf,html,pptx,slidecast] [--force]` | Build final outputs into `docs/presentations/` and `output/slidecasts/` (`--all` builds all decks) |
| `pack <target...> [--name id] [--default-lang lang] [--out path] [--no-viewer]` | Pack 1–N built slidecast bundles into one `.slidecast.json` + standalone `.preview.html` viewer (host-only, no Docker) |
| `watch <doc-name> [--port 8080]` | Run local live-reload preview server for human editing |

To register all `agentic/skills/` (including `presentation`) in `agy` and Claude Code, run `just -f agentic/Justfile link-skills` (or `python3 agentic/scripts/link-skills.py --workspace .`).

---

## Adding a New Engine

To support another rendering backend (for example, `slidev` or `typst`):
1. Create `agentic/tools/presentation/engines/<engine>/Dockerfile` and runner entrypoint implementing `--manifest`, `--repo-root`, `--cache-dir`, `--output-dir`, and `--action check|preview|build|watch`.
2. `presentation.py` automatically discovers every `engines/<engine>/Dockerfile` and maps `engine = "<engine>"` in `Presentation.toml` to `ghcr.io/oldienki/presentation-<engine>:latest`.
3. Add build/publish targets to `agentic/Justfile`.

---

## Completion Checklist

- [ ] `Presentation.toml` declares metadata, `engine`, `formats`, and ordered `[[segments]]`.
- [ ] All technical claims, diagrams, and metrics are grounded in the actual codebase/docs (zero links to `docs/proposals/`).
- [ ] Key commands include realistic (trimmed) sample outputs; skill/agent-based decks include a concrete (preferably captured) user–agent dialogue example.
- [ ] Speaker notes (`<!-- ... -->`) carry detailed narration while slides stay concise.
- [ ] `presentation.py check <doc-name>` passes with zero errors (no overflow, no broken/missing images).
- [ ] Preview PNGs (`presentation.py preview <doc-name>`) were visually inspected and look balanced.
- [ ] Final artifacts built into `docs/presentations/<doc-name>.<ext>` via `presentation.py build <doc-name>`.

---

## Anti-Patterns

* **Documentation wall on slides:** Pasting full prose paragraphs or 40-line code blocks onto a slide instead of distilling visual anchors and moving narration to speaker notes.
* **Shipping without visual inspection:** Trusting Markdown syntax without checking overflow and inspecting rendered PNG slides.
* **Giant Mermaid graphs:** Stuffing 20+ nodes into one diagram so labels become unreadable in PDF/PNG.
* **Bare commands without output:** Listing CLI commands that illustrate a key concept without showing what their output looks like (even trimmed), leaving readers guessing how to read the result.
* **Abstract agent/skill slides without a transcript:** Describing an agent workflow or skill only in theory instead of showing a concrete (ideally captured) dialogue with tool calls and outcomes.
* **Hardcoding engine frontmatter in segments:** Putting `marp: true` or `theme:` inside `<segment>.md` instead of `Presentation.toml`.
* **Editing compiled outputs manually:** Modifying `.pdf` or `.html` directly instead of editing `docs/presentations/src/<doc-name>/` and rebuilding.
