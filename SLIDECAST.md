# SLIDECAST.md — Multilingual Dual-Theme Blog Slidecast Workflow

This document defines the workflow for authoring, validating, visually verifying, and packing lightweight, blog-ready slidecasts in three languages (`en`, `ru`, `es`) and two color themes (`light`, `dark`).

Slidecasts share the source directory (`docs/presentations/src/<slug>/`), manifest schema (`Presentation.toml`), and CLI ([presentation.py](tools/presentation/presentation.py)) documented in [PRESENTATION.md](PRESENTATION.md), but focus strictly on embeddable web slidecasts rather than PDF/PPTX decks.

## Operating Model

* **Default payload format:** Semantic **HTML + inline SVG** (`engine = "typst"`, `formats = ["slidecast"]`, default `slide_format = "html"`). Slides render with native browser web fonts and CSS Container Queries (`cqw`) for razor-sharp typography, selectable text/code, and ~20–40× smaller bundles than outlined SVG (~175 KB raw / ~25 KB gzip for 48 slides).
* **Fallback formats (explicit opt-in only):**
  * Pass `--slidecast-format svg` only when native `.typ` segments or outlined Typst vector glyphs are required.
  * Use `engine = "marp"` (`slide_format = "webp"`) only when the slidecast requires raster images (screenshots, photographs, oscilloscope captures).
* **Default language matrix:** Three parallel decks with strict 1:1 structural parity:
  * Master deck: `<slug>` (`lang = "en"`, unless the user or `docs/NOTES.md` sets another master language).
  * Localized decks: `<slug>-ru` (`lang = "ru"`, `master = "<slug>"`) and `<slug>-es` (`lang = "es"`, `master = "<slug>"`).
* **Dual themes always:** Every deck declares both `light = "clean-light"` and `dark = "technical-dark"` under `[themes]` so the embedded player switches cleanly with the host blog's light/dark mode.
* **Deliverables:** One portable multi-language `slidecast-pack` v1 bundle (`output/slidecasts/<slug>.slidecast.json`, gitignored) plus a zero-server standalone QA viewer (`output/slidecasts/<slug>.preview.html`). Sources live under `docs/presentations/src/<slug>{,-ru,-es}/` and are committed to Git.
* **Downstream pipeline:** A finished slidecast can be imported directly into a static blog (for example via a project's `./upload-slidecast` script in `docs/NOTES.md`) or extended with local ONNX TTS narration via [DEEPDIVE.md](DEEPDIVE.md).

---

## Authoring Workflow (Phases 0–6)

### Phase 0: Environment & Project Rules

1. Read `docs/NOTES.md` (if present) for project-specific language lists, default language, web font setup, or blog import commands.
2. Verify the host CLI and Typst Docker image (or Marp image if raster assets are needed):

```bash
python3 agentic/tools/presentation/presentation.py list
docker image inspect ghcr.io/oldienki/presentation-typst:latest >/dev/null 2>&1 \
  || python3 agentic/tools/presentation/presentation.py build-image --engine typst
```

### Phase 1: Source Grounding & Storyboard

Before writing any slides, ground every claim in the source article, `docs/`, and live code (never link to `docs/proposals/` or `docs/proposals/done/`; follow [STYLE.md](STYLE.md)), then propose a compact storyboard to the user:

1. **Scope & audience:** Confirm the topic, target languages (default `en`, `ru`, `es`), master language (default `en`), and whether raster images are needed (`engine = "typst"` by default; `engine = "marp"` only for rasters).
2. **Blog slide budget:** Target **6–10 slides** total (including cover). Blog readers skim embedded slidecasts inside an article column (~736px wide), so keep decks tighter than conference talks.
3. **Storyboard table:** List segments, slide count, 1-line takeaway, and visual layout per slide (diagram, two-column split, table + callout, code + output, dialogue). Wait for user alignment before authoring.

### Phase 2: Master Deck Authoring (`<slug>`)

Scaffold the master deck with `engine = "typst"` (which automatically configures `formats = ["slidecast"]` and dual `[themes]`):

```bash
python3 agentic/tools/presentation/presentation.py init <slug> \
  --engine typst \
  --title "<Master Title>" \
  --subtitle "<Short Subtitle>" \
  --lang en
```

Author modular Markdown segments under `docs/presentations/src/<slug>/` following blog-column slide hygiene:

* **One idea per slide.** Target <= 50–80 visible words, <= 5–6 bullets, and <= 12 lines per code block. Put deeper commentary in speaker notes (`<!-- ... -->`), which appear in the player's Notes drawer and seed future [DEEPDIVE.md](DEEPDIVE.md) scripts.
* **Plan for RU/ES expansion.** Russian and Spanish phrasing is typically 15–25% longer than English. Leave comfortable vertical breathing room on the master deck so localized slides do not overflow.
* **Crisp inline Mermaid diagrams.** Use 4–7 nodes with short labels; horizontal `flowchart LR` above 3–4 bullets fits `16:9` at 736px width best. Avoid giant graphs.
* **Visual variety.** Alternate cover, two-column splits (`<div class="two-cols"><div>...</div><div>...</div></div>`), Mermaid diagrams, compact tables + `.callout` boxes, short command outputs, and concrete transcripts.
* **Clean HTML/Markdown nesting.** Leave blank lines around Markdown blocks inside `<div class="two-cols">` and `<div class="callout">` so both `md_to_html.py` and `md_to_typst.py` parse nested code fences, lists, and callouts reliably. Never add Marp YAML frontmatter to segment files.

### Phase 3: Native Multilingual Adaptation (`<slug>-ru`, `<slug>-es`) & Parity Gate

Scaffold the two localized decks with the exact same segment filenames and order, setting `master = "<slug>"` in each `Presentation.toml`:

```bash
python3 agentic/tools/presentation/presentation.py init <slug>-ru --engine typst --lang ru --title "<Заголовок>"
python3 agentic/tools/presentation/presentation.py init <slug>-es --engine typst --lang es --title "<Título>"
```

Adapt each localized deck **natively** for its language rather than doing literal word-for-word translation:

* Translate and naturally adapt headings, bullets, badges, Mermaid node and edge labels, table headers, callouts, footer text, and speaker notes.
* Keep exact 1:1 structural parity: identical segment filenames, `[[segments]]` order, slide count per segment, slide IDs, and chapter count.
* Tighten verbose RU/ES phrasing where needed so every slide remains uncluttered.

Run the host-only structural parity gate before building (zero Docker):

```bash
python3 agentic/tools/presentation/presentation.py check-parity <slug> <slug>-ru <slug>-es --strict
```

Fix any segment, slide-count, or chapter mismatch until `check-parity --strict` exits with `0`.

### Phase 4: Dual-Theme Validation, Build & Packing

1. **Validate all three decks in both themes (`light` and `dark`):**

```bash
python3 agentic/tools/presentation/presentation.py check <slug>
python3 agentic/tools/presentation/presentation.py check <slug>-ru
python3 agentic/tools/presentation/presentation.py check <slug>-es
```

Under `engine = "typst"`, `check` runs deterministic `typst query` overflow detection in both `light` and `dark` themes, catching dense slides and verbose RU/ES translations early.

2. **Build all three decks** (defaults to `slide_format = "html"` for Markdown decks):

```bash
python3 agentic/tools/presentation/presentation.py build <slug>
python3 agentic/tools/presentation/presentation.py build <slug>-ru
python3 agentic/tools/presentation/presentation.py build <slug>-es
```

3. **Pack into one multi-language bundle + standalone QA viewer:**

```bash
python3 agentic/tools/presentation/presentation.py pack <slug> <slug>-ru <slug>-es \
  --name <slug> \
  --default-lang en
```

This writes `output/slidecasts/<slug>.slidecast.json` and `output/slidecasts/<slug>.preview.html`.

### Phase 5: Mandatory Visual QA (Light + Dark, All Languages)

Never deliver a slidecast without visually inspecting the rendered output across **both themes** and **all languages**:

* Open `output/slidecasts/<slug>.preview.html` (or capture screenshots in headless Chrome/Chromium in **Grid** mode for `EN`, `RU`, `ES` in both `Light` and `Dark`, plus **Blog** `736px` view on diagram, table, code, and two-column slides).
* Alternatively, render dual-theme PNGs via `presentation.py preview <doc> --theme all` and inspect them with the file reader.
* Check specifically for:
  * Vertical overflow or tight bottom margins (especially in `ru` and `es`).
  * Mermaid diagram readability, contrast, and clean edge-label backgrounds in both Light and Dark themes.
  * Clean inline code alignment, no stray Markdown tokens (`**`, `` ` ``), and balanced two-column heights.
* Fix any defect in `docs/presentations/src/<slug>*/`, re-run `check-parity`, `check`, `build`, and `pack`, and re-verify visually.

### Phase 6: Optional Blog Import & Handoff

If the host repository defines a slidecast import workflow in `docs/NOTES.md` (for example `./upload-slidecast`):

1. Import `output/slidecasts/<slug>.slidecast.json` with `--name <slug> --default-lang <master-lang>`.
2. Embed `![<Localized Caption>](slidecast:<slug>)` in each localized post (`ru`, `en`, `es`).
3. Verify the embedded player in the blog's dev server and production build (language switcher, light/dark sync, fullscreen, and zero console/build errors).

Report back to the user with:
* Source paths (`docs/presentations/src/<slug>{,-ru,-es}/`).
* Packed bundle size (raw and gzip) and standalone viewer path (`output/slidecasts/<slug>.preview.html`).
* Confirmation of `check-parity --strict`, dual-theme `check`, and visual QA results.

---

## Completion Checklist

- [ ] Master deck (`<slug>`) and localized decks (`<slug>-ru`, `<slug>-es`) declare `engine = "typst"`, `formats = ["slidecast"]`, `[themes]` (`light` + `dark`), and `master = "<slug>"` on localized decks.
- [ ] All technical claims, diagrams, and commands match live code/docs (zero links to `docs/proposals/`).
- [ ] `presentation.py check-parity <slug> <slug>-ru <slug>-es --strict` exits with `0`.
- [ ] `presentation.py check` passes with `0` errors on all three decks (both themes).
- [ ] All three decks built (`slide_format = "html"`, or `"webp"` only if raster assets are required) and packed into `output/slidecasts/<slug>.slidecast.json` + `<slug>.preview.html`.
- [ ] Visual QA completed across Light and Dark themes and all three languages (zero clipping, readable Mermaid labels, balanced layouts).
- [ ] If integrating into a blog, imported catalog/pack verified in local preview and full production build.

---

## Anti-Patterns

* **Using Typst SVG or WebP when HTML + inline SVG suffices:** Outlined Typst SVG bloats bundles ~35× and loses OS font hinting; WebP loses vector sharpness and requires R2/CDN asset uploads. Default to `slide_format = "html"` for text + Mermaid decks.
* **Literal word-for-word translation:** Produces stiff RU/ES headings and overflowing slides. Adapt idiomatically while preserving 1:1 slide ID parity.
* **Skipping `check-parity --strict`:** Causes broken slide synchronization when readers switch languages mid-deck in the blog player.
* **Inspecting only one theme or only English:** Dark-mode Mermaid contrast issues and RU/ES text wrapping bugs only show up when you verify both themes and all three languages visually.
* **Packing temporary `-html` suffixed IDs:** Default `presentation.py build` already outputs `html` under `output/slidecasts/<slug>/`; keep pack IDs clean (`<slug>`).
