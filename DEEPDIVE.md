# DEEPDIVE.md — Local Technical Audio & Slide-Video Deep Dive Workflow

This document defines the workflow, script format, pronunciation rules, slide synchronization, and local Dockerized TTS/video tooling for producing two-host technical "Deep Dive" episodes (`mp3` audio and slide-synchronized `mp4` video) from project documentation, codebase facts, and presentations.

## Operating Model

* **Source of truth:** Every episode lives as plain-text Markdown dialogue segments and a `DeepDive.toml` manifest under `docs/deepdives/src/<slug>/` (tracked in Git).
* **Generated media stays out of Git:** Compiled audio, video, and narrated slidecast bundles (`mp3`, `opus`, `wav`, `mp4`, `<slug>.slidecast/`) are written to `output/deepdives/` (gitignored). Per-line TTS caches and preview clips live in `.cache/deepdive/` (gitignored).
* **100% local synthesis:** All built-in engines run completely offline inside non-root Docker containers on CPU (`kokoro` ONNX for natural English and Spanish, and `cosyvoice` running Fun-CosyVoice3-0.5B `Q8_0` via native C++/GGML `audio.cpp` with weights cached on the host under `~/.cache/deepdive/models` for Russian). No source documents or scripts leave the machine.
* **Pluggable TTS engines:** Each episode declares `engine = "kokoro"` or `engine = "cosyvoice"` in `DeepDive.toml`. Adding another engine only requires creating `agentic/tools/deepdive/engines/<engine>/Dockerfile` and `runner.py`.
* **Per-line SHA256 cache:** Every spoken turn is cached individually by `(engine, voice, speed, lang, speech_text)`. Editing one line re-synthesizes only that line and re-stitches audio/video in seconds via `ffmpeg` with EBU R128 loudness normalization.
* **Declarative slide sync (zero manual timestamps):** For `mp4` video, dialogue segments declare `<!-- slide: ... -->` cues referencing slides from a linked presentation under `docs/presentations/src/<doc-name>/`. Exact per-slide durations, smooth crossfades, MP4 chapters, and toggleable soft subtitles are computed automatically from synthesized clip lengths.

---

## Directory Layout & Naming Rules

```text
docs/deepdives/
└── src/
    └── <slug>/                    # English by default; localized episodes use `<slug>-<lang>`
        ├── DeepDive.toml          # Metadata, engine, voices, pronunciation glossary, segment order
        ├── intro.md               # Dialogue segment 1
        ├── walkthrough.md         # Dialogue segment 2
        └── takeaways.md           # Dialogue segment 3

output/deepdives/                  # Gitignored compiled audio/video/slidecast outputs
├── <slug>.mp3
├── <slug>.mp4                     # Slide-synced H.264 video with chapters + soft subtitles
└── <slug>.slidecast/              # Portable dual-theme narrated slidecast bundle
    ├── slidecast.json             # Schema v1 manifest (slides, audio, subtitles, timeline, chapters)
    ├── audio.m4a                  # Normalized mono AAC 48 kHz 96k (+faststart)
    ├── subtitles.vtt              # UTF-8 WebVTT subtitles with <v Speaker> tags
    └── slides/{light,dark}/...    # Copied dual-theme slides from linked presentation bundle

.cache/deepdive/                   # Gitignored per-line WAV cache, silence clips, previews
├── tts/<engine>/<hash>.wav
└── <slug>/preview-<segment>.mp3
```

### Naming & Language Rules

* **Default language:** Write episodes in **English** (`lang = "en"`, default engine `kokoro`) unless the user explicitly requests another language.
* **Localized episodes:** Append `-<lang>` (ISO 639-1 code, for example `-ru`) to `<slug>` for non-English episodes — `system-architecture` (English, `kokoro`) and `system-architecture-ru` (Russian, `cosyvoice`).
* Name segment files by narrative beat (`intro.md`, `internals.md`, `scenario-one.md`) rather than numeric prefixes — `DeepDive.toml` controls playback order.

---

## `DeepDive.toml` Reference

```toml
[deepdive]
title = "Service Architecture Deep Dive"
subtitle = "Walkthrough of core subsystems and failure modes"
author = "Engineering Team"
date = "2026-12"
lang = "en"                        # Default "en"; non-English uses `<slug>-<lang>`
engine = "kokoro"                  # "kokoro" (EN/ES) | "cosyvoice" (RU, audio.cpp Q8_0)
formats = ["mp3", "mp4"]           # "mp3", "opus", "wav", "mp4", "slidecast"
output_dir = "output/deepdives"    # Gitignored output directory
presentation = "system-architecture"  # Optional: link presentation in docs/presentations/src/<doc>/ for MP4
slide_transition_ms = 300          # Crossfade duration between slides in MP4 (0 = hard cut)
subtitles = true                   # Embed soft toggleable subtitle track in MP4
turn_pause_ms = 150                # Natural snappy pause when switching speakers
same_speaker_pause_ms = 80         # Short pause on consecutive turns by one speaker
segment_pause_ms = 550             # Breath pause between segments
normalize_loudness = true          # EBU R128 loudness normalization (-16 LUFS)

[voices]
Hannah = { voice = "af_heart", speed = 1.12, role = "Host" }
Michael = { voice = "am_michael", speed = 1.18, role = "Expert" }
# Optional 3rd persona (--speakers 3):
# Sam = { voice = "am_adam", speed = 1.14, role = "Skeptic" }

[pronunciation]                    # Expanded only for TTS; scripts & subtitles stay clean
"gRPC" = "G-R-P-C"
"SQLite" = "sequel-light"
"JSONL" = "J-son-L"

[lint]
max_turn_words = 85                # Keep dialogue punchy, avoid monologues
min_words = 120
max_words = 3000
max_slide_secs = 90                # Warn if one slide stays up too long without switching

[[segments]]
file = "intro.md"
title = "Opening & Mental Model"

[[segments]]
file = "walkthrough.md"
title = "Real Failure Walkthrough"
```

### Built-in Local Engines & Voices

| Engine | Languages | Recommended Voices | Notes |
| :--- | :--- | :--- | :--- |
| `kokoro` | English (US/UK), ES, FR, IT, PT, JA, ZH | US: `am_michael`, `af_heart`, `am_adam`; UK: `bf_emma`, `bm_george`; ES: `em_alex`, `ef_dora`, `em_santa`, plus weighted blends (`ef_dora:0.65+af_bella:0.35`, `em_alex:0.55+bm_george:0.45`) | Natural conversational prosody on CPU (82M ONNX). See [docs/VOICES.md](docs/VOICES.md) for top 5 voices & default roles. |
| `cosyvoice` | Russian (default for `--lang ru`), EN, ES, ZH, JA, KO, DE, FR, IT | RU (24 kHz): `ru_sofia` (**Оксана**), `ru_filip` (**Евгений**), `ru_ludvig`, `ru_tanja`, `ru_lidiya`, or custom `ref:<path>[|<transcript>]` | Fun-CosyVoice3-0.5B `Q8_0` (Apache 2.0) on native C++/GGML `audio.cpp` with per-ISA AVX2/AVX-512 dispatch and direct HiFT vocoder kernels. Single ~2.1 GiB GGUF cached on host in `~/.cache/deepdive/models/audio-cpp/`. Auto-uses 2 CPU workers on >=16-core hosts (`COSYVOICE_WORKERS`). |

### Shared Pronunciation Dictionary

Pronunciation rules apply **only to TTS speech text** (subtitles and transcripts preserve original spelling) and merge across three layers (later layers override earlier ones; setting `""` disables an inherited rule):

1. **Framework defaults:** [tools/deepdive/pronunciation.toml](tools/deepdive/pronunciation.toml) (`[all]`, `[en]`, `[ru]`, `[es]`, optional `[<lang>.<engine>]`).
2. **Project dictionary (optional):** `docs/deepdives/pronunciation.toml` in the consumer repository for project-specific product names, acronyms, and loanwords.
3. **Episode overrides:** `[pronunciation]` inside `DeepDive.toml`.

Rules support exact terms (`"SHA256" = "shah two fifty six"`), trailing stem wildcards (`"слайдкэст*" = "слайдкаст*"`, preserving inflected endings), case-sensitive ALL-CAPS acronyms (`AI`, `API`, `PR`), and case-insensitive regular words. For CosyVoice 3 Russian (`ru`), combining acute accents (`U+0301`) are not trained tokens; map English loanword calques with wrong stress to their native English spelling (for example `"пропозал" = "proposal"`).

---

## Dialogue Segment Syntax

Segments are plain Markdown files designed to read cleanly in Git diffs and editors:

```markdown
# Opening & Mental Model

<!-- slide: title -->

**Alex:** Welcome back! Today we're unpacking why grepping one log file fails on a multi-plane router.

<!-- slide: overview.md#1 -->

**Maya:** Because three different subsystems handle the packet, and each one fails in a completely different way.

<!-- pause: 400ms -->

**Alex:** Walk me through those three planes first.
```

Rules enforced by `deepdive.py check`:
* Every spoken turn starts with `**Speaker:** <text>` where `Speaker` is declared in `[voices]`.
* Headings (`# ...`) and ordinary HTML comments (`<!-- ... -->`) are ignored by TTS.
* Use `<!-- pause: 400ms -->` (or `<!-- pause: 1.2s -->`) for dramatic beats or topic shifts.
* Do **not** include fenced code blocks, raw URLs, raw filesystem paths (`/etc/app/foo.conf`), or long hex hashes in spoken turns — paraphrase them into natural spoken language and map technical acronyms in `[pronunciation]`.

---

## Synchronized Slide Video (`mp4`)

When `presentation = "<doc-name>"` is set in `DeepDive.toml` and `mp4` is included in `formats` (or passed via `--formats mp4`):

1. **Automatic slide rendering:** `deepdive.py` checks `.cache/presentation/<doc-name>/slides/manifest.json` against source modification times in `docs/presentations/src/<doc-name>/` and runs `presentation.py preview <doc-name>` automatically whenever slides are missing or stale.
2. **Slide addressing via `<!-- slide: ... -->`:**
   * `<!-- slide: title -->` (or `cover` / `Presentation.toml`) — auto-generated cover slide.
   * `<!-- slide: overview.md#1 -->` — preferred stable reference (`<segment-file>#<1-based-local-slide>`), resilient when slides are added or reordered in other segments.
   * `<!-- slide: section:tools.md -->` — auto-generated section divider slide.
   * `<!-- slide: 5 -->` — 1-based global slide number.
3. **Automatic timing, transitions, chapters & subtitles:**
   * Each slide remains visible for the exact combined duration of every turn and pause until the next `<!-- slide: ... -->` marker. Changing speaker `speed` or editing phrasing automatically re-syncs the entire video.
   * `slide_transition_ms` controls smooth `xfade` transitions (`300` ms default; `0` for instant hard cuts).
   * Encodes compact `1600×900` H.264 (`-tune stillimage -g 240 -pix_fmt yuv420p`) + `AAC 48 kHz 128k` (EBU R128 `loudnorm`) + `-movflags +faststart`.
   * Embeds clickable **MP4 chapters** from `[[segments]]` titles and a toggleable **soft subtitle track** (`mov_text`) built from clean `raw_text` (preserving real technical spelling rather than phonetic TTS expansions).
4. **Slide pacing rule:** Aim to switch slides every **15–60 seconds** at natural topic shifts (`check` warns if a single slide stays up longer than `max_slide_secs`, default `90`s).

## Portable Narrated Slidecast (`slidecast`)

When `presentation = "<doc-name>"` is set in `DeepDive.toml` and `"slidecast"` is included in `formats` (or passed via `--formats slidecast`):

1. **Automatic dual-theme deck export:** `deepdive.py` checks `output/slidecasts/<doc-name>/slidecast.json` freshness against `docs/presentations/src/<doc-name>/` and runs `presentation.py build <doc-name> --formats slidecast` automatically when missing or stale.
2. **Portable bundle output:** `deepdive.py build` writes `output/deepdives/<slug>.slidecast/` atomically (preventing self-overwrite even when `<slug> == <presentation>`), bundling:
   * `audio.m4a`: EBU R128 loudness-normalized mono AAC (`48 kHz`, `96k`, `-movflags +faststart`).
   * `subtitles.vtt`: UTF-8 WebVTT captions with `<v Speaker>` voice spans.
   * `slides/{light,dark}/...`: dual-theme slides copied from the linked presentation bundle.
   * `slidecast.json`: schema v1 manifest (`mode = "deepdive"`) with monotonic millisecond `timeline[]` keyed by stable `slide_id` (`title`, `intro.md#1`, …) and chapter timestamps (`timeline[-1].end_ms == audio.duration_ms`).
3. **Multilingual `Article -> Presentation -> DeepDive` workflow (`ru` / `en` / `es`):** Verify 1:1 structural parity across localized decks with `presentation.py check-parity <master> <loc...> --strict`, then script each language's DeepDive dialogue natively (`cosyvoice` for `ru`, `kokoro` for `en` and `es`) using the same `<!-- slide: ... -->` progression so web players switch languages cleanly by active slide ID.

---

## Authoring Workflow (Phases 0–5)

### Phase 0: Environment Readiness

Ensure the required local TTS Docker image (and `presentation-marp` when building `mp4`) is available:

```bash
python3 agentic/tools/deepdive/deepdive.py list
docker image inspect ghcr.io/oldienki/deepdive-kokoro:latest >/dev/null 2>&1 \
  || python3 agentic/tools/deepdive/deepdive.py build-image --engine kokoro
```

### Phase 1: Scope, Audience & Episode Outline

Align with the user before writing the full script:
1. **Source material:** Identify which presentations (`docs/presentations/src/<doc>/`, including speaker notes!), technical docs (`docs/*.md`), and QA/case studies feed the episode.
2. **Language, formats & duration:** Default English (`kokoro`), `mp3` audio or `["mp3", "mp4"]` synced to a presentation, typically 5–10 minutes (~750–1,500 words).
3. **Host roles & outline:** Assign complementary personas (for example, Alex = curious practitioner asking sharp "why" questions; Maya = systems engineer explaining mechanisms and gotchas) and propose the ordered segment list.

### Phase 2: Codebase & Documentation Grounding

* Verify every claim, command name, flag, metric, and failure scenario against the actual source code, technical docs, and presentation speaker notes.
* Follow [STYLE.md](STYLE.md) reference rules: never cite temporary proposals (`docs/proposals/`).

### Phase 3: Conversational Scripting, Pronunciation & Slide Cues

Initialize the scaffold if starting a new episode:

```bash
python3 agentic/tools/deepdive/deepdive.py init <slug> \
  --title "<Title>" \
  --lang en \
  --engine kokoro
```

Write each segment for **the ear, not the eye**:
* **Conversational turns:** Aim for 15–55 words per turn (1–3 sentences). Break complex explanations into back-and-forth exchanges rather than long monologues.
* **Spoken signposting:** Translate tables, diagrams, and CLI outputs into clear mental pictures ("Imagine three lanes...", "The first column shows why rule ten was rejected...").
* **Pronunciation hygiene:** Add every acronym, product name, CLI flag (`--sni`, `--reset-source`), underscored identifier (`policy_sha256`, `reload_source`), and large number to `[pronunciation]` in `DeepDive.toml` so TTS pronounces them cleanly while scripts and subtitles stay readable.
* **Speaker speed & rhythm:** Tune per-voice `speed` in `[voices]` and turn pauses in `[deepdive]` so the dialogue feels brisk and engaging rather than sluggish.
* **Slide cues (`mp4`):** Place `<!-- slide: ... -->` right before the turn that introduces each visual, matching the slide's topic directly.

### Phase 4: Lint & Audio/Video Preview Verification

Run the host static check (validates TOML, speakers, turn balance, slide references, slide pacing, estimated runtime, and unpronounceable paths/URLs/hex):

```bash
python3 agentic/tools/deepdive/deepdive.py check <slug> --strict
```

Synthesize a single segment preview and **listen to the audio** (and inspect video frames if targeting `mp4`) to verify pronunciation, speaker speed/contrast, and slide transitions:

```bash
python3 agentic/tools/deepdive/deepdive.py preview <slug> --segment intro.md
# Or preview with synchronized slides:
python3 agentic/tools/deepdive/deepdive.py preview <slug> --segment intro.md --formats mp4
```

Fix any mispronounced identifiers in `[pronunciation]`, adjust voice `speed`, or tighten phrasing — the per-line SHA256 cache re-synthesizes only modified turns.

### Phase 5: Final Build & Verification

Build the final normalized outputs into `output/deepdives/<slug>.<ext>`:

```bash
python3 agentic/tools/deepdive/deepdive.py build <slug>
```

Verify:
1. `check <slug> --strict` exits with `0` errors and `0` warnings.
2. Every requested format (`output/deepdives/<slug>.mp3` / `.mp4` / `.slidecast`) exists and plays cleanly; for `mp4`, confirm streams (`h264`, `aac` 48 kHz, `mov_text` subtitles), chapters, and sampled slide transitions match the narration.
3. Re-running `build <slug>` without edits reports `[up-to-date]`.
4. To package 1–3 localized `slidecast` bundles into a single portable `.slidecast.json` (+ sibling `<name>.<lang>.m4a` and standalone `<name>.preview.html` viewer in Blog/Presentation/Grid layouts), run:
   ```bash
   python3 agentic/tools/deepdive/deepdive.py pack <slug-ru> <slug-en> <slug-es> --name <pack-id>
   ```

---

## CLI Quick Reference

All commands run from the host project root using `python3 agentic/tools/deepdive/deepdive.py`:

| Command | Description |
| :--- | :--- |
| `build-image [--engine kokoro\|cosyvoice\|all]` | Build local TTS engine Docker image(s) |
| `init <slug> [options]` | Scaffold `docs/deepdives/src/<slug>/` with `DeepDive.toml` and starter segment |
| `list` | List all Deep Dives, languages, engines, and built artifact status |
| `check <slug> [--segment f] [--strict]` | Host-only static lint (speakers, duration, slide refs, slide pacing, unpronounceable tokens) |
| `preview <slug> [--segment f] [--formats mp3,mp4,slidecast]` | Synthesize preview MP3, MP4, or slidecast into `.cache/deepdive/<slug>/` |
| `build <slug> [--formats mp3,opus,wav,mp4,slidecast] [--force]` | Synthesize final normalized outputs into `output/deepdives/` (`--all` builds all) |
| `pack <target...> [--name id] [--default-lang lang] [--out path] [--no-viewer]` | Pack 1–N built narrated slidecast bundles into one `.slidecast.json` + `.m4a` + standalone `.preview.html` viewer (host-only, no Docker) |

---

## Completion Checklist

- [ ] `DeepDive.toml` declares metadata, local `engine`, `[voices]` (with tuned `speed`), `[pronunciation]`, and ordered `[[segments]]` (plus `presentation` when building `mp4`).
- [ ] Technical facts and scenarios match the real codebase, docs, and presentation speaker notes.
- [ ] `deepdive.py check <slug> --strict` passes with zero errors and zero warnings.
- [ ] Preview audio was listened to for pronunciation, pacing, and voice speed; for `mp4`, slide sync, transitions, chapters, and subtitles were verified.
- [ ] Final artifacts built into `output/deepdives/<slug>.<ext>` (gitignored) and repeat `build` reports `[up-to-date]`.
