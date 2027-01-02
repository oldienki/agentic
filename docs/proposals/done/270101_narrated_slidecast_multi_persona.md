# Architecture Proposal: Narrated Multi-Persona Slidecasts (2–3 Speakers) and Standalone Player Parity
<!-- Link base: write standard relative Markdown links resolved from this file's directory (docs/proposals/). -->

> **Note:** This proposal follows the workflow defined in [PROPOSAL.md](../../PROPOSAL.md).

- **Author:** AI Agent Session
- **Created:** 2027-01-01
- **Status:** implemented
- **Implemented:** 2027-01-01

## 1. Summary

Extend the blog slidecast workflow ([SLIDECAST.md](../../SLIDECAST.md)) and underlying DeepDive/Slidecast tooling so any 3-language, dual-theme HTML + inline SVG slidecast can optionally include DeepDive-style multi-persona narration (2 or 3 speakers with explicit roles, optional author directives from the source document, `PLAY` controls, per-speaker visual distinction, slide-to-audio seek sync, interactive clickable transcript, and optional single-file `--embed-audio` standalone HTML export).

## 2. Motivation

Today, [SLIDECAST.md](../../SLIDECAST.md) produces silent 3-language dual-theme HTML + inline SVG slidecasts, while [DEEPDIVE.md](../../DEEPDIVE.md) documents 2-host audio/video narration separately. Four concrete gaps prevent a seamless narrated slidecast workflow:

1. **Missing 3rd Russian/English Piper voices and speaker presets:** [tools/deepdive/engines/piper/Dockerfile](../../tools/deepdive/engines/piper/Dockerfile) pre-bakes only 2 Russian voices (`ru_RU-dmitri-medium`, `ru_RU-irina-medium`) and 2 English voices (`en_US-lessac-medium`, `en_US-ryan-medium`). [tools/deepdive/deepdive.py](../../tools/deepdive/deepdive.py) (`default_voices_toml`) only scaffolds 2 voices (`Alex` and `Maya`) with no `--speakers 2|3` option or optional speaker `role` metadata.
2. **No speaker metadata in `slidecast.json` or `slidecast-pack`:** [tools/deepdive/common.py](../../tools/deepdive/common.py) (`VoiceSpec`, `assemble_slidecast`) and [tools/presentation/slidecast_pack.py](../../tools/presentation/slidecast_pack.py) (`pack_slidecast`) omit structured `speakers` metadata (`[{ name, role }]`), so players cannot display speaker roles or assign stable per-speaker badge colors across 2–3 personas.
3. **Viewer UX gaps for narrated multi-persona playback:** [tools/presentation/slidecast_viewer.html](../../tools/presentation/slidecast_viewer.html) renders all speaker badges with a single color, does not show total duration on the Play button, does not seek audio when stepping slides via `←`/`→`, lacks a collapsible interactive transcript drawer, lacks an iOS pseudo-fullscreen fallback, and cannot optionally inline audio via `--embed-audio` for single-file sharing.
4. **No unified document-brief-to-narration guidance in `SLIDECAST.md`:** Authors may or may not embed explicit topics, slide transition points, or persona roles in the source document; [SLIDECAST.md](../../SLIDECAST.md) needs clear explicit-brief vs implicit-storyboard phases covering both silent and narrated slidecasts.

## 3. Current Architecture

- **Slide rendering:** [tools/presentation/engines/typst/runner.py](../../tools/presentation/engines/typst/runner.py) builds dual-theme `output/slidecasts/<doc>/` bundles (`slide_format = "html"` by default for Markdown decks).
- **Narration synthesis:** [tools/deepdive/common.py](../../tools/deepdive/common.py) parses `[voices]` into `VoiceSpec` (already supports N speakers in dialogue scripts `**Speaker:** ...`), resolves `<!-- slide: ... -->` markers against `output/slidecasts/<presentation>/slidecast.json`, synthesizes per-line WAVs via `kokoro` (EN/ES: `em_alex`, `ef_dora`, `em_santa`) or `piper` (RU/EN), and emits `output/deepdives/<slug>.slidecast/` with `slidecast.json`, `audio.m4a`, `subtitles.vtt`, and copied dual-theme slides.
- **Multi-language packing & viewer:** [tools/presentation/slidecast_pack.py](../../tools/presentation/slidecast_pack.py) merges 1–N bundles into `<name>.slidecast.json` + sidecar `<name>.<lang>.m4a` + `<name>.preview.html` (rendered from [tools/presentation/slidecast_viewer.html](../../tools/presentation/slidecast_viewer.html)). Both `presentation.py pack` and `deepdive.py pack` call `pack_slidecast`.

```mermaid
flowchart LR
    Src["Source Doc / Code"] --> Slides["docs/presentations/src/slug*"]
    Src --> Script["docs/deepdives/src/slug*"]
    Slides --> PresBuild["presentation.py build (HTML+SVG)"]
    PresBuild --> RawSC["output/slidecasts/slug*"]
    RawSC --> DDBuild["deepdive.py build --formats slidecast"]
    Script --> DDBuild
    DDBuild --> NarrSC["output/deepdives/slug*.slidecast"]
    NarrSC --> Pack["deepdive.py pack"]
    Pack --> Out["slug.slidecast.json + slug.<lang>.m4a + slug.preview.html"]
```

## 4. Proposed Changes

### Structural & Tooling Changes

1. **Third voice support in Piper Dockerfile and `deepdive.py init`:**
   - Add `ru/ru_RU/denis/medium/ru_RU-denis-medium` and `en/en_US/amy/medium/en_US-amy-medium` to [tools/deepdive/engines/piper/Dockerfile](../../tools/deepdive/engines/piper/Dockerfile). (Kokoro already ships `em_alex`, `ef_dora`, `em_santa` for ES and `am_michael`, `af_heart`, `am_adam` for EN.)
   - Add `--speakers 2|3` (default `2`) to `deepdive.py init` in [tools/deepdive/deepdive.py](../../tools/deepdive/deepdive.py), emitting clean 2- or 3-persona `[voices]` presets (including optional `role` fields) for `en` (`kokoro`/`piper`), `ru` (`piper`), and `es` (`kokoro`).

2. **Optional `role` on `VoiceSpec` and `speakers` array in `slidecast.json` / `slidecast-pack`:**
   - Extend `VoiceSpec` in [tools/deepdive/common.py](../../tools/deepdive/common.py) with `role: str = ""` (parsed from optional `role = "..."` in `[voices.<Speaker>]`, backwards compatible when omitted).
   - Emit `"speakers": [{"name": spk, "role": spec.role}]` in `narrated_manifest` inside `assemble_slidecast` in [tools/deepdive/common.py](../../tools/deepdive/common.py) (preserving declaration order from `[voices]`).
   - Preserve optional `"speakers"` per language in `pack_slidecast` inside [tools/presentation/slidecast_pack.py](../../tools/presentation/slidecast_pack.py) (validated as a list of `{ "name": str, "role": str }`).
   - Relax speaker-balance warning threshold in `common.py` cleanly for 3 speakers (keep `share > 0.78` for dominance detection, and warn if a declared speaker has `0` turns).

3. **Optional `--embed-audio` flag on `pack` (`slidecast_pack.py`, `deepdive.py`, `presentation.py`):**
   - Add `embed_audio: bool = False` to `pack_slidecast` and `render_viewer_html` in [tools/presentation/slidecast_pack.py](../../tools/presentation/slidecast_pack.py), exposed as `--embed-audio` on `deepdive.py pack` and `presentation.py pack`.
   - Default (`embed_audio=False`): keeps sidecar `<name>.<lang>.m4a` files untouched (fast `file://` loading, compact HTML).
   - When `--embed-audio` is passed: builds a viewer-only copy of the JSON payload where each language's `audio.data_uri = "data:audio/mp4;base64,..."` is embedded inside `<name>.preview.html` (while `<name>.slidecast.json` keeps its clean portable relative `audio.file` for blog upload pipelines).

4. **Standalone HTML Player upgrade ([tools/presentation/slidecast_viewer.html](../../tools/presentation/slidecast_viewer.html)):**
   - **Play button with duration:** When `mode === "deepdive"` and audio exists, display `▶ Play · MM:SS` (and `❚❚ Pause` while playing); hide all audio controls in silent `mode === "deck"`.
   - **Per-speaker badges (up to 3 distinct palettes in Light & Dark) + roles:** Map each speaker from `langData.speakers` (or first-seen order in WebVTT cues) to stable color classes `.sub-speaker-0`, `.sub-speaker-1`, `.sub-speaker-2` and display `Name · Role` when `role` is non-empty.
   - **Slide-to-audio seek sync:** When stepping manually (`←`/`→`) in a narrated language, jump `audio.currentTime` to the first timeline cue's `start_ms` matching the target `slide.id` so pressing `Play` immediately narrates the visible slide.
   - **Collapsible interactive Transcript drawer:** Add a `Transcript` toggle button (visible in `mode === "deepdive"` when `subtitles_vtt` has cues; collapsed by default) showing all dialogue turns with colored speaker badges and timestamps; clicking any cue seeks audio and updates the active slide, and playback highlights/auto-scrolls the active cue.
   - **Audio source resolution:** Prefer `audio.data_uri` (when `--embed-audio` was used), else `resolveAssetUrl(audio.file)`.
   - **CSS pseudo-fullscreen fallback:** Mirror `:fullscreen` with `[data-pseudo-fs]` (`position: fixed; inset: 0; z-index: 9999`) + `Escape` exit when `requestFullscreen` is unavailable or rejected.

5. **Unified Skill & Workflow Documentation ([SLIDECAST.md](../../SLIDECAST.md), [skills/slidecast/SKILL.md](../../skills/slidecast/SKILL.md), [DEEPDIVE.md](../../DEEPDIVE.md)):**
   - Extend [SLIDECAST.md](../../SLIDECAST.md) with an optional **Narration Track (DeepDive Mode, 2–3 Personas)**:
     - **Explicit vs implicit source brief:** Detect optional author hints in the source document (topics, transition points, persona count/roles, tone) and apply them directly; when absent, propose 2 vs 3 personas, roles, slide transitions, and target runtime during Phase 1 Storyboard for user approval.
     - Orchestrate `docs/presentations/src/<slug>{,-ru,-es}/` + `docs/deepdives/src/<slug>{,-ru,-es}/` (`formats = ["slidecast"]`, `presentation = "<slug>*"`), `deepdive.py check`, `deepdive.py build`, and `deepdive.py pack` (with optional `--embed-audio`).
     - Document mixed-language narration support (e.g., audio on selected languages while others stay silent decks).
   - Update [skills/slidecast/SKILL.md](../../skills/slidecast/SKILL.md) description and body to cover both silent and 2–3 persona narrated blog slidecasts.
   - Update [DEEPDIVE.md](../../DEEPDIVE.md) voice table to list `ru_RU-denis-medium`, `en_US-amy-medium`, `em_santa`, and optional `role` on `[voices]`.

## 5. Trade-offs

### Benefits
- **Zero engine duplication:** Reuses per-line SHA256 TTS caching, EBU R128 loudness normalization, WebVTT generation, and slide-sync math from `tools/deepdive/`.
- **Zero extra JSON bloat for transcripts:** Interactive transcript reuses the existing `subtitles_vtt` string already packed in `slidecast.json`.
- **Backwards compatible:** Existing 2-host manifests without `role` or `speakers` continue to work identically.

### Costs and Risks
- **Larger Piper Docker image (~60 MB extra):** Baking 2 additional medium ONNX voices (`denis`, `amy`) increases `deepdive-piper:latest` size moderately. Mitigated by GitHub Actions path-filtered builds and Docker layer caching.
- **Large HTML when `--embed-audio` is used:** Base64 adds ~33% to audio size. Mitigated by making `--embed-audio` strictly opt-in (default keeps lightweight sidecar `.m4a` files).

### Alternatives Considered
- **Storing narration scripts inside `docs/presentations/src/<slug>/`:** Rejected because it would split DeepDive path resolution across two directory roots and break independent caching between slide visual edits and narration synthesis.

## 6. Implementation Plan

Execute via [WORKFLOW.md](../../WORKFLOW.md) (Standard plan tier in local `project/PLAN_narrated_slidecast_multi_persona.md`).

- **Task 1 — Piper 3rd voices & `deepdive` multi-persona metadata (`role`, `--speakers 2|3`, `speakers` in manifest):**
  - **Goal:** Support 2 or 3 personas with optional `role` metadata across EN/RU/ES in `common.py`, `deepdive.py`, and `engines/piper/Dockerfile`.
  - **Files to touch:** `tools/deepdive/engines/piper/Dockerfile`, `tools/deepdive/common.py`, `tools/deepdive/deepdive.py`, `tools/deepdive/tests/test_deepdive.py`.
  - **Approach:** Add `ru_RU-denis-medium` and `en_US-amy-medium` to Piper Dockerfile; add `role: str = ""` to `VoiceSpec`, emit `speakers` in `assemble_slidecast`, add zero-turn speaker warning in `lint_script`, add `--speakers 2|3` to `deepdive.py init` and `default_voices_toml`.
  - **Tips:** Keep `VoiceSpec.role` excluded from TTS cache keys so changing a role label does not invalidate synthesized WAV caches.

- **Task 2 — `slidecast_pack.py` & CLI (`speakers` passthrough + `--embed-audio`):**
  - **Goal:** Preserve `speakers` metadata in `slidecast-pack` v1 and support optional `--embed-audio` in standalone HTML viewers.
  - **Files to touch:** `tools/presentation/slidecast_pack.py`, `tools/presentation/presentation.py`, `tools/deepdive/deepdive.py`, `tools/presentation/tests/test_slidecast_pack.py`.
  - **Approach:** Normalize and validate optional `speakers` list per language in `pack_slidecast`; when `embed_audio=True` and `write_viewer=True`, create a deep copy of `pack_payload` for `render_viewer_html` injecting `audio.data_uri` (base64 `data:audio/mp4;base64,...`) without mutating the written `.slidecast.json`. Expose `--embed-audio` on both `pack` CLIs.

- **Task 3 — Standalone viewer (`slidecast_viewer.html`) narrated multi-persona UX:**
  - **Goal:** Upgrade the single-file viewer with `▶ Play · MM:SS`, 3-color speaker badges + roles, slide-to-audio seek sync, collapsible interactive Transcript drawer, `data_uri` playback, and pseudo-fullscreen fallback.
  - **Files to touch:** `tools/presentation/slidecast_viewer.html`.
  - **Approach:** Map speaker names to indices `0..2` (cyclic modulo 3 for >3) for `.sub-speaker-0/1/2`; render role suffix cleanly via `textContent` (no `innerHTML` XSS); seek `audioEl.currentTime` on manual `stepSlide` when `mode === "deepdive"`; render transcript rows from parsed `vttCues` with click-to-seek and active highlight; add `[data-pseudo-fs]` fallback matching `:fullscreen`.

- **Task 4 — Workflow & Skill Documentation (`SLIDECAST.md`, `skills/slidecast/SKILL.md`, `DEEPDIVE.md`):**
  - **Goal:** Document explicit/implicit source brief extraction, 2–3 persona narration workflow, mixed-language narration, `--embed-audio`, and updated Piper/Kokoro 3rd voices.
  - **Files to touch:** `SLIDECAST.md`, `skills/slidecast/SKILL.md`, `DEEPDIVE.md`.
  - **Approach:** Keep all links relative and valid for `agentic-lint.py --self --strict`, follow `STYLE.md`, and never link to `docs/proposals/`.

## 7. Implementation Guidance

- **Approach rationale:** Keeping `docs/presentations/src/` and `docs/deepdives/src/` decoupled preserves independent build caches while `SLIDECAST.md` presents one unified workflow to the author and agent.
- **Prerequisites:** Read `tools/deepdive/common.py` (`VoiceSpec`, `parse_manifest`, `lint_script`, `assemble_slidecast`), `tools/presentation/slidecast_pack.py` (`pack_slidecast`, `render_viewer_html`), and `tools/presentation/slidecast_viewer.html`.
- **Tips and hints:**
  - Host scripts must remain Python 3.11+ standard library only (`docs/NOTES.md`).
  - Run `just -f Justfile test` and `just -f Justfile lint-self` after edits.
  - Remember `build-image --engine piper` to verify the updated Piper Dockerfile builds and downloads `ru_RU-denis-medium` + `en_US-amy-medium` cleanly.
- **Reference material:**
  - `docs/NOTES.md` — repo test commands and stdlib-only constraint.
  - `tools/deepdive/common.py` — manifest parsing, linting, and narrated `slidecast.json` assembly.
  - `tools/presentation/slidecast_pack.py` — multi-language pack schema and viewer embedding.
  - `tools/presentation/slidecast_viewer.html` — standalone player Shadow DOM template and playback logic.

## 8. Testing Strategy

- **Unit tests (Testing Triad):**
  - `tools/deepdive/tests/test_deepdive.py`:
    - Happy path: 3-persona manifest with `role` fields, `init --speakers 3` for `en`/`ru`/`es`, `assemble_slidecast` emitting `speakers` array alongside `slide_format = "html"`.
    - Edge cases: backwards-compatible 2-speaker manifest without `role`; changing `role` does not change TTS line cache key.
    - Negative cases: invalid `--speakers 4` rejected; declared speaker with 0 spoken turns emits lint warning; invalid non-string `role` rejected.
  - `tools/presentation/tests/test_slidecast_pack.py`:
    - Happy path: packing narrated HTML+SVG slidecast preserves `speakers`, `--embed-audio` injects `data:audio/mp4;base64,...` into `.preview.html` while keeping `.slidecast.json` clean with relative `audio.file`.
    - Edge cases: mixed silent (`deck`) + narrated (`deepdive`) languages with `--embed-audio`.
    - Negative cases: malformed `speakers` entry in manifest rejected cleanly.
- **Integration & E2E verification:**
  - Rebuild `ghcr.io/oldienki/deepdive-piper:latest` and verify `ru_RU-denis-medium` synthesizes clean Russian audio.
  - Run `just -f Justfile test` and `just -f Justfile lint-self` (`0 error(s), 0 warning(s)`).
  - Visually verify a packed 3-speaker narrated `.preview.html` in headless Chrome (Play button duration, 3 speaker badge colors + roles, collapsible transcript click-to-seek, slide-to-audio seek).

## 9. Open Questions

- None (`blocking`: none; `non-blocking`: none — all four design choices were confirmed with the user).

## Validation Record

- **Validated:** 2027-01-01
- **Commit:** e0f8542
- **Body fingerprint:** sha256:d3736a4981d5
- **Scope checked:** `tools/deepdive/common.py`, `tools/deepdive/deepdive.py`, `tools/deepdive/engines/piper/Dockerfile`, `tools/deepdive/engines/kokoro/runner.py`, `tools/presentation/slidecast_pack.py`, `tools/presentation/presentation.py`, `tools/presentation/slidecast_viewer.html`, `SLIDECAST.md`, `DEEPDIVE.md`.
- **Findings:** Corrected function names (`assemble_slidecast`, `lint_script`), confirmed `turn_cache_key` excludes `role`, verified `em_santa` live synthesis in `deepdive-kokoro:latest`, and confirmed `ru_RU-denis-medium` + `en_US-amy-medium` availability in `rhasspy/piper-voices` v1.0.0.
- **Outcome:** ready
