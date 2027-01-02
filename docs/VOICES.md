# VOICES.md — Multi-Language Voice Catalog & Default Persona Roles

This catalog defines the **five recommended local CPU voices** for each supported blog slidecast language (`en`, `ru`, `es`) and assigns **default persona roles** for DeepDive narration.

## Default 2-Role Knowledge Model

By default, narrated slidecasts use a **2-role conversation** (**Host + Expert**):

1. **Host (Ведущая / Anfitriona):** Introduces herself by name, guides the narrative arc of the slidecast, and frames questions from the **general meaning of the source document** (the article or primary doc the slidecast is built from).
2. **Expert (Эксперт / Experto):** Addresses the Host by name and draws from **all available project documentation and live source code** to explain mechanics, invariants, concrete commands, edge cases, and architectural trade-offs.

When a topic benefits from a third perspective (for example a dedicated skeptic or reviewer), pass `--speakers 3` or declare a 3-person cast in a source document's `<!-- slidecast-brief ... -->` block.

---

## English (`en` — `engine = "kokoro"`, 24 kHz)

| # | Voice ID | Persona Name | Gender & Accent | Default Speed | Default Role | Character Fit |
| :---: | :--- | :--- | :--- | :---: | :--- | :--- |
| 1 | `af_heart` | **Hannah** | Female (US) | `1.12` | **Host** *(default #1)* | Expressive, warm host; narrates the main story from the source document. |
| 2 | `am_michael` | **Michael** | Male (US) | `1.18` | **Expert** *(default #2)* | Grounded, confident expert; clarifies details from project docs and source code. |
| 3 | `am_adam` | Sam | Male (US) | `1.14` | *Optional #3: Skeptic* | Direct challenger; probes operational cost, edge cases, and scaling risks. |
| 4 | `bf_emma` | Emma | Female (UK) | `1.10` | *Alternate #4: Reviewer* | Calm, articulate reviewer; well suited for security and code audits. |
| 5 | `bm_george` | George | Male (UK) | `1.08` | *Alternate #5: Practitioner* | Measured analytical voice for benchmarks and production stories. |

Default 2-persona `[voices]` block (`deepdive.py init --lang en`):

```toml
[voices]
Hannah = { voice = "af_heart", speed = 1.12, role = "Host" }
Michael = { voice = "am_michael", speed = 1.18, role = "Expert" }
```

---

## Russian (`ru` — `engine = "cosyvoice"` / Fun-CosyVoice3-0.5B, 24 kHz)

Fun-CosyVoice3-0.5B (Apache 2.0) is the default local CPU Russian engine using zero-shot reference cloning for natural conversational Russian intonation. Model weights (~4.4 GB) are stored outside the Docker image in the host cache (`~/.cache/deepdive/models/Fun-CosyVoice3-0.5B-2512`, overridable via `DEEPDIVE_MODELS_DIR`), and the container runs strictly as the non-root host user. Fast CPU alternatives: `engine = "silero"` (v5, 48 kHz, ~0.1× RTF) and `engine = "piper"` (lightweight ONNX fallback).

| # | Voice ID | Persona Name | Gender & Reference | Default Speed | Default Role | Character Fit |
| :---: | :--- | :--- | :--- | :---: | :--- | :--- |
| 1 | `ru_sofia` | **Оксана** | Female (`Sofia Hellen` ref) | `1.00` | **Ведущая / Host** *(default #1)* | Clear, expressive female host; leads the narrative from the main document. |
| 2 | `ru_filip` | **Евгений** | Male (`Filip Traverse` ref) | `1.00` | **Эксперт / Expert** *(default #2)* | Grounded, energetic male expert; explains concrete mechanics from project docs and code. |
| 3 | `ru_ludvig` | Виктор | Male (`Ludvig Milivoj` ref) | `1.00` | *Optional #3: Скептик / Skeptic* | Steady analytical challenger; questions trade-offs and edge cases. |
| 4 | `ru_tanja` | Татьяна | Female (`Tanja Adelina` ref) | `1.00` | *Alternate #4: Практик / Practitioner* | Warm conversational tone for practical walkthroughs. |
| 5 | `ru_lidiya` | Лидия | Female (`Lidiya Szekeres` ref) | `1.00` | *Alternate #5: Ревьюер / Reviewer* | Calm narrative clarity for concise summaries and audits. |

Custom repo-relative reference clips are also supported via `voice = "ref:docs/deepdives/voices/my_host.wav|Reference transcript"` (or omit `|...` for cross-lingual cloning).

Default 2-persona `[voices]` block (quote Cyrillic keys in TOML):

```toml
[voices]
"Оксана" = { voice = "ru_sofia", speed = 1.0, role = "Ведущая" }
"Евгений" = { voice = "ru_filip", speed = 1.0, role = "Эксперт" }
```

Fast CPU alternative (`engine = "silero"`): `xenia` (**Оксана**), `eugene` (**Евгений**), `aidar`, `kseniya`, `baya`.

---

## Spanish (`es` — `engine = "kokoro"`, 24 kHz)

Kokoro ships three native Spanish voices (`em_alex`, `ef_dora`, `em_santa`) and supports weighted style blending (`voiceA:weight+voiceB:weight`) in `engines/kokoro/runner.py`.

| # | Voice ID | Persona Name | Gender & Style | Default Speed | Default Role | Character Fit |
| :---: | :--- | :--- | :--- | :---: | :--- | :--- |
| 1 | `ef_dora:0.65+af_bella:0.35` | **Blanca** | Female (ES blend) | `1.06` | **Anfitriona / Host** *(default #1)* | Lively, conversational host; carries the main thread from the source document. |
| 2 | `em_alex` | **Alejandro** | Male (ES) | `1.08` | **Experto / Expert** *(default #2)* | Clear, confident expert; unpacks details from project docs and source code. |
| 3 | `em_santa` | Mateo | Male (ES) | `1.06` | *Optional #3: Escéptico / Skeptic* | Deeper resonant challenger for trade-offs and failure modes. |
| 4 | `ef_dora` | Dora | Female (ES) | `1.05` | *Alternate #4: Revisora / Reviewer* | Steady, articulate voice for structured design reviews. |
| 5 | `em_alex:0.55+bm_george:0.45` | Gabriel | Male (ES blend) | `1.05` | *Alternate #5: Práctico / Practitioner* | Calmer analytical tone for benchmarks and field stories. |

Default 2-persona `[voices]` block (`deepdive.py init --lang es`):

```toml
[voices]
Blanca = { voice = "ef_dora:0.65+af_bella:0.35", speed = 1.06, role = "Anfitriona" }
Alejandro = { voice = "em_alex", speed = 1.08, role = "Experto" }
```

---

## Overriding Personas & Roles in a Source Document

Any source article or technical doc can declare an optional `<!-- slidecast-brief ... -->` comment block to override cast size (`2` or `3`), voice IDs, names, or roles for one or all languages. When omitted, [SLIDECAST.md](../SLIDECAST.md) uses the default 2-role Host + Expert cast above.

```markdown
<!-- slidecast-brief
mode: narrated
speakers: 2
tone: clear technical walkthrough
cast:
  en:
    - Hannah (af_heart) — Host
    - Michael (am_michael) — Expert
  ru:
    - Оксана (ru_sofia) — Ведущая
    - Евгений (ru_filip) — Эксперт
  es:
    - Blanca (ef_dora:0.65+af_bella:0.35) — Anfitriona
    - Alejandro (em_alex) — Experto
transitions:
  - problem.md#1: why ad-hoc prompts fail
  - lifecycle.md#2: trivial path vs risk override
-->
```

---

## Local Voice Audition Previews

Self-contained HTML audition pages (gitignored under `output/deepdives/`) let you compare all five voices per language on the same technical sample before committing a cast:

- `output/deepdives/voices-preview-en.html`
- `output/deepdives/voices-preview-ru.html`
- `output/deepdives/voices-preview-es.html`
