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
* **Optional DeepDive Narration (Default: 2-Role Host + Expert, Optional 3rd Persona):** Any slidecast can stay **silent** (`mode = "deck"`) or add conversational **DeepDive narration** (`mode = "deepdive"`). By default, narration uses **2 distinct roles** defined in [docs/VOICES.md](docs/VOICES.md):
  * **Host** (`Hannah` / `Оксана` / `Blanca`) — introduces herself by name and narrates the core story and flow from the **general meaning of the source document**.
  * **Expert** (`Michael` / `Евгений` / `Alejandro`) — addresses the Host by name and draws from **all available project documentation and live source code** to clarify mechanics, invariants, concrete commands, and trade-offs.
  * A 3rd persona (such as `Skeptic`) is supported via `--speakers 3` or explicit document directives. When audio is present, both the standalone single-page HTML player (`<slug>.preview.html`) and blog player automatically expose `▶ Play · MM:SS`, timeline scrubbing, speed, `CC` subtitles with per-speaker colors/roles, slide-to-audio seek sync, and a collapsible interactive transcript. Mixed-language mode is supported.
* **Deliverables:** One portable multi-language `slidecast-pack` v1 bundle (`output/slidecasts/<slug>.slidecast.json`, gitignored), optional sidecar `<slug>.<lang>.m4a` audio tracks, and a single-page standalone HTML player (`output/slidecasts/<slug>.preview.html`; pass `--embed-audio` to inline audio as base64 data URIs for single-file sharing). Sources live under `docs/presentations/src/<slug>{,-ru,-es}/` (slides) and `docs/deepdives/src/<slug>{,-ru,-es}/` (optional narration scripts) and are committed to Git.
* **Downstream pipeline:** A finished slidecast can be imported directly into a static blog (for example via a project's `./upload-slidecast` script in `docs/NOTES.md`) or rendered into standalone `mp3`/`mp4` via [DEEPDIVE.md](DEEPDIVE.md).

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

1. **Scope & audience:** Confirm the topic, target languages (default `en`, `ru`, `es`), master language (default `en`), whether narration is requested (`silent` vs `narrated` on all or selected languages), and whether raster images are needed (`engine = "typst"` by default; `engine = "marp"` only for rasters).
2. **Source directives (explicit vs implicit):** Inspect the source document for explicit author hints (topics, slide transition points, persona count `2` or `3`, speaker names/roles, tone, or pacing). Consult [docs/VOICES.md](docs/VOICES.md) for the 5 recommended voices per language (`en`, `ru`, `es`) and the default 2-role Host + Expert cast (`Hannah`/`Michael`, `Оксана`/`Евгений`, `Blanca`/`Alejandro`).
   * If explicit directives are present (e.g., an author brief section or `<!-- slidecast-brief ... -->` block overriding cast/voices for any language), treat them as the binding blueprint.
   * If absent and narration is requested, default to the **2-role Host + Expert** format (Host grounded in the source document's high-level meaning; Expert grounded in full project docs + source code), propose slide transition beats and target runtime (typically 3–6 minutes), and align with the user during storyboard review.
3. **Blog slide budget:** Target **6–10 slides** total (including cover). Blog readers skim embedded slidecasts inside an article column (~736px wide), so keep decks tighter than conference talks.
4. **Storyboard table:** List segments, slide count, 1-line takeaway, visual layout per slide, and (when narrated) speaker focus and transition points. Wait for user alignment before authoring.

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

3. **Optional Narration Track (DeepDive Mode, 2–3 Personas):**

If narration is enabled for all or selected languages, scaffold and synthesize `docs/deepdives/src/<slug>{,-ru,-es}/` linked to the built presentation slidecasts (`presentation = "<slug>"`, `formats = ["slidecast"]`):

```bash
# Scaffold default 2-role Host + Expert cast (en/es use kokoro; ru uses cosyvoice; add --speakers 3 if needed)
python3 agentic/tools/deepdive/deepdive.py init <slug> \
  --lang en --formats slidecast --presentation <slug>
python3 agentic/tools/deepdive/deepdive.py init <slug>-ru \
  --lang ru --formats slidecast --presentation <slug>-ru
python3 agentic/tools/deepdive/deepdive.py init <slug>-es \
  --lang es --formats slidecast --presentation <slug>-es
```

* Set optional `role = "..."` on each `[voices.<Speaker>]` entry (changing `role` does not invalidate cached TTS audio).
* Drive slide switches declaratively with `<!-- slide: <segment.md>#<n> -->` markers grounded in the source document's transition points.
* Validate (`deepdive.py check <slug>*` — checks unknown speakers, 0-turn speakers, slide refs, raw URLs/paths, and slide pacing) and build (`deepdive.py build <slug>* --formats slidecast`).

4. **Pack into one multi-language bundle + single-page HTML player:**

```bash
# Silent slidecast:
python3 agentic/tools/presentation/presentation.py pack <slug> <slug>-ru <slug>-es \
  --name <slug> \
  --default-lang en

# Narrated (or mixed narrated + silent) slidecast:
python3 agentic/tools/deepdive/deepdive.py pack <slug> <slug>-ru <slug>-es \
  --name <slug> \
  --default-lang en
# Add --embed-audio to inline audio data URIs into <slug>.preview.html for single-file sharing.
```

This writes `output/slidecasts/<slug>.slidecast.json` (or `output/deepdives/<slug>.slidecast.json`), sidecar `<slug>.<lang>.m4a` tracks when narrated, and the single-page standalone HTML player `<slug>.preview.html`.

### Phase 5: Mandatory Visual QA (Light + Dark, All Languages)

Never deliver a slidecast without visually inspecting the rendered output across **both themes** and **all languages**:

* Open `output/slidecasts/<slug>.preview.html` (or capture screenshots in headless Chrome/Chromium in **Grid** mode for `EN`, `RU`, `ES` in both `Light` and `Dark`, plus **Blog** `736px` view on diagram, table, code, and two-column slides).
* Alternatively, render dual-theme PNGs via `presentation.py preview <doc> --theme all` and inspect them with the file reader.
* Check specifically for:
  * Vertical overflow or tight bottom margins (especially in `ru` and `es`).
  * Mermaid diagram readability, contrast, and clean edge-label backgrounds in both Light and Dark themes.
  * Clean inline code alignment, no stray Markdown tokens (`**`, `` ` ``), and balanced two-column heights.
  * When narrated: `▶ Play · MM:SS` button, distinct speaker badge colors + roles for all 2–3 personas, slide-to-audio seek on `←`/`→`, and clickable interactive transcript rows.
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
