<!-- _class: compact -->
<span class="badge">Flujo autónomo • 1 / 2</span>

# Etapa 4: Workflow autónomo y salvaguardas

<div class="two-cols">
<div>

### Bucle en disco (`WORKFLOW.md`)
- **Memoria externa:** un `project/PLAN_*.md` activo por rama sobrevive reinicios
- **Testing Triad:** cada tarea cubre **Happy Path**, **Edge Cases** y **Negative Cases**
- **Puertas (`TESTING_NOTES.md`):** *Fast* → *Dependency* → *Final*
- **Commits atómicos:** solo archivos de la tarea, sin cambios ajenos ni secretos

</div>
<div>

### Frenos integrados

<div class="callout warn">
<strong>Circuit Breaker:</strong> Tras <strong>2 intentos fallidos</strong>, se detiene, marca <code>blocked</code>, registra evidencia y pide ayuda.
</div>

- Fallos de baseline, entorno o tests inestables no gastan reintentos
- Tests en hardware o privilegiados piden confirmación

</div>
</div>

<!--
Al guardar el plan en project/ fuera de Git, cualquier sesión nueva retoma desde la última tarea pendiente. Las puertas ejecutan las herramientas reales definidas en docs/TESTING_NOTES.md y el circuit breaker corta bucles infinitos.
-->

---

<!-- _class: compact -->
<span class="badge">Flujo autónomo • 2 / 2</span>

# Revisión por roles y cierre del ciclo

```mermaid
flowchart LR
    Diff["Diff del plan<br/>base..HEAD"] --> RP["1. REVIEW_PLAN<br/>Rutas por rol"]
    RP --> IR["2. INTERMEDIATE<br/>Checklists JIT"]
    IR --> FR["3. FINAL_REVIEW<br/>Síntesis y escala"]
    FR -->|"Critical / Warn"| Fix["Ciclo corto<br/>Máx. 2 vueltas"]
    Fix --> FR
    FR -->|"APPROVE"| Arch["Final Gate<br/>Archivo y Sync"]
```

- **Roles por lenguaje** (Rust, Go, Python, F#, Bash): Concurrency, Unsafe, Process Safety, Systems Architect
- **Escalado de severidad:** dos roles marcando `WARNING` en la misma zona escalan a `CRITICAL`
- **Subagentes paralelos (`REVIEW_AGENTS.md`):** contexto limpio que elimina el sesgo del autor
- **Cierre limpio:** Final gate en `HEAD`, archivar `DONE_*.md` y `proposals/done/`, actualizar `ARCHITECTURE.md` y `Sketch`

<!--
Revisar el propio diff en una sola pasada deja escapar fallos sutiles. La Fase 5 ejecuta una revisión por roles en tres etapas, aplica correcciones acotadas y cierra sincronizando la arquitectura viva y el boceto.
-->
