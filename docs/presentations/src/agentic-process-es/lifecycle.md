<span class="badge">Ciclo de vida • Paso 1 / 2</span>

# Ciclo de cuatro etapas + sincronización

```mermaid
flowchart LR
    Idea["Idea"] --> S1["1. Sketch<br/>Visión y hoja"]
    S1 --> S2["2. Proposal<br/>Corte concreto"]
    S2 --> S3["3. Validation<br/>Auditar código"]
    S3 -->|Enmienda| S2
    S3 -->|Limpio| S4["4. Implement<br/>Plan y revisión"]
    S4 --> Sync["Sincronizar<br/>Arch y Sketch"]
```

- **Sketch (`docs/sketches/`)** — visión general y hoja de ruta; nunca se ejecuta directo
- **Proposal (`docs/proposals/`)** — especificación autocontenida, decisiones y pruebas
- **Validation (`VALIDATE.md`)** — audita contra el código vivo y sella huella SHA256
- **Implement (`WORKFLOW.md`)** — `PLAN_*.md` local, pruebas Triad, revisión y archivo

<!--
Cada etapa genera un artefacto claro. El sketch explora la dirección; el proposal define un corte concreto; la validación audita archivos e invariantes reales antes de codificar; la implementación cierra sincronizando ARCHITECTURE.md y la hoja de ruta.
-->

---

<!-- _class: compact -->
<span class="badge">Ciclo de vida • Paso 2 / 2</span>

# Rigor proporcional y Risk Override

| Tipo de tarea | Punto de entrada | Qué se ejecuta |
| :--- | :--- | :--- |
| Nuevo subsistema / varias fases | Etapa 1 (`/sketch`) | Ciclo completo `1 → 2 → 3 → 4` |
| Corte del sketch o cambio de arq. | Etapa 2 (`/proposal`) | `2 → 3 → 4` |
| Bugfix local / refactor menor | Etapa 4 (`/implement`) | **Minor** (1 archivo, ≤50 líneas) o **Standard** |
| Errata, doc o fix ≤10 líneas | **Trivial Path** | Confirmar → test → Fast gate → 1 commit |
| Auditoría aislada de PR / rama | `/review` | Solo revisión por roles en 3 etapas |

<div class="callout warn">
<strong>Risk Override:</strong> Tocar seguridad/auth, APIs públicas, esquemas de BD, concurrencia o infraestructura eleva cualquier cambio automáticamente a un plan <strong>Standard</strong>.
</div>

<!--
El rigor escala con el tamaño y el riesgo. Los cambios triviales omiten planes tras confirmación explícita, mientras que un cambio de cinco líneas en autenticación o bloqueos se promueve automáticamente a un plan Standard completo.
-->
