# VOICES.md — Multi-Language Voice Catalog & Default Persona Roles

This catalog defines the **five recommended local CPU voices** for each supported blog slidecast language (`en`, `ru`, `es`) and assigns **default persona roles to three of the five** (`Host`, `Architect`, `Skeptic`).

Authors and agents use this reference when writing a source document brief or scaffolding `DeepDive.toml` manifests under `docs/deepdives/src/<slug>/`. All voices run 100% offline on CPU inside the `deepdive-kokoro` (EN/ES) and `deepdive-silero` (RU) Docker images.

---

## English (`en` — `engine = "kokoro"`, 24 kHz)

| # | Voice ID | Gender & Accent | Default Speed | Default Role | Character Fit |
| :---: | :--- | :--- | :---: | :--- | :--- |
| 1 | `am_michael` | Male (US) | `1.18` | **Host** *(default #1)* | Warm, energetic presenter; steers transitions and summarizes takeaways. |
| 2 | `af_heart` | Female (US) | `1.12` | **Architect** *(default #2)* | Clear, expressive explainer; walks through system internals and invariants. |
| 3 | `am_adam` | Male (US) | `1.14` | **Skeptic** *(default #3)* | Direct, crisp challenger; probes edge cases, risks, and operational cost. |
| 4 | `bf_emma` | Female (UK) | `1.10` | *Alternate: Reviewer* | Calm, articulate reviewer; well suited for audits, security, and trade-offs. |
| 5 | `bm_george` | Male (UK) | `1.08` | *Alternate: Practitioner* | Measured, analytical tone; strong for benchmarks and field stories. |

Default 3-persona `[voices]` block (`deepdive.py init --lang en --speakers 3`):

```toml
[voices]
Alex = { voice = "am_michael", speed = 1.18, role = "Host" }
Maya = { voice = "af_heart", speed = 1.12, role = "Architect" }
Sam = { voice = "am_adam", speed = 1.14, role = "Skeptic" }
```

---

## Russian (`ru` — `engine = "silero"` v5, 48 kHz)

Silero TTS v5 is the default Russian engine (`put_accent`, `put_yo`, `put_stress_homo`, and `put_yo_homo` enabled automatically; manual `+` stress marks supported on rare terms such as `проп+озал`). Fallback lightweight ONNX engine: `engine = "piper"` (`ru_RU-dmitri-medium`, `ru_RU-irina-medium`, `ru_RU-denis-medium`).

| # | Voice ID | Gender | Default Speed | Default Role | Character Fit |
| :---: | :--- | :--- | :---: | :--- | :--- |
| 1 | `aidar` | Male | `1.00` | **Ведущий / Host** *(default #1)* | Confident, clear male host; drives pacing and slide transitions. |
| 2 | `xenia` | Female | `1.00` | **Архитектор / Architect** *(default #2)* | Crisp, natural female voice; explains structure, flows, and invariants. |
| 3 | `eugene` | Male | `1.00` | **Скептик / Skeptic** *(default #3)* | Deeper, grounded male voice; challenges assumptions and failure modes. |
| 4 | `kseniya` | Female | `1.00` | *Alternate: Практик / Practitioner* | Warm conversational tone; great for practical examples and stories. |
| 5 | `baya` | Female | `1.00` | *Alternate: Ревьюер / Reviewer* | Structured announcer clarity; strong for concise summaries and audits. |

Default 3-persona `[voices]` block (quote Cyrillic keys in TOML):

```toml
[voices]
"Алекс" = { voice = "aidar", speed = 1.0, role = "Ведущий" }
"Майя" = { voice = "xenia", speed = 1.0, role = "Архитектор" }
"Сэм" = { voice = "eugene", speed = 1.0, role = "Скептик" }
```

---

## Spanish (`es` — `engine = "kokoro"`, 24 kHz)

Kokoro ships three native Spanish voices (`em_alex`, `ef_dora`, `em_santa`) and supports weighted style blending (`voiceA:weight+voiceB:weight`) in `engines/kokoro/runner.py` to provide five distinct Spanish personas with zero extra model downloads.

| # | Voice ID | Gender & Style | Default Speed | Default Role | Character Fit |
| :---: | :--- | :--- | :---: | :--- | :--- |
| 1 | `em_alex` | Male (ES) | `1.08` | **Anfitrión / Host** *(default #1)* | Energetic, clear male host; introduces topics and guides flow. |
| 2 | `ef_dora` | Female (ES) | `1.05` | **Arquitecta / Architect** *(default #2)* | Articulate, steady female voice; explains architecture and design rules. |
| 3 | `em_santa` | Male (ES) | `1.06` | **Escéptico / Skeptic** *(default #3)* | Deeper resonant male voice; questions overhead, risk, and scaling limits. |
| 4 | `ef_dora:0.65+af_bella:0.35` | Female (ES blend) | `1.06` | *Alternate: Práctica / Practitioner* | Brighter conversational female blend for hands-on examples. |
| 5 | `em_alex:0.55+bm_george:0.45` | Male (ES blend) | `1.05` | *Alternate: Revisor / Reviewer* | Calmer analytical male blend for code reviews and trade-offs. |

Default 3-persona `[voices]` block (`deepdive.py init --lang es --speakers 3`):

```toml
[voices]
Alex = { voice = "em_alex", speed = 1.08, role = "Anfitrión" }
Maya = { voice = "ef_dora", speed = 1.05, role = "Arquitecta" }
Sam = { voice = "em_santa", speed = 1.06, role = "Escéptico" }
```

---

## Overriding Personas & Roles in a Source Document

Any source article or technical doc can declare an optional `<!-- slidecast-brief ... -->` comment block to override cast size (`2` or `3`), voice IDs, names, or roles for one or all languages. When omitted, [SLIDECAST.md](../SLIDECAST.md) uses the three default roles above (or the first two for a 2-persona deck).

```markdown
<!-- slidecast-brief
mode: narrated
speakers: 3
tone: candid engineering trade-off review
cast:
  en:
    - Alex (am_michael) — Host
    - Emma (bf_emma) — Security Reviewer
    - George (bm_george) — Systems Engineer
  ru:
    - Алекс (aidar) — Ведущий
    - Ксения (kseniya) — Инженер по безопасности
    - Евгений (eugene) — Системный архитектор
  es:
    - Alex (em_alex) — Anfitrión
    - Clara (ef_dora:0.65+af_bella:0.35) — Seguridad
    - Mateo (em_alex:0.55+bm_george:0.45) — Arquitecto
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
