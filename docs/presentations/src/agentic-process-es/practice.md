<!-- _class: compact -->
<span class="badge">Uso diario • 1 / 2</span>

# Escalar el rigor sin burocracia

| Tipo de tarea | Entrada | Qué se ejecuta |
| :--- | :--- | :--- |
| Errata o fix ≤10 líneas | **Trivial Path** | Confirmar → test → Fast gate → 1 commit |
| Fix local (≤50 líneas) | **Minor Plan** | Plan corto + tests Triad + puertas |
| Corte o cambio local | `/proposal` | `Proposal → Validate → Workflow` |
| Subsistema / función nueva | `/sketch` | `Sketch → Research → Proposal → Workflow` |
| Dudas o auditoría de PR | `/research` · `/review` | Spike aislado o revisión en 3 etapas |

<div class="callout warn">
<strong>Risk Override:</strong> Seguridad, APIs públicas, esquemas BD, concurrencia o despliegue suben siempre a plan <strong>Standard</strong>.
</div>

<!--
El rigor se adapta al tamaño y al riesgo del cambio: arreglos mínimos pasan por Trivial Path sin papeleo, pero cinco líneas en autenticación o bloqueos activan automáticamente el plan Standard completo.
-->

---

<!-- _class: compact -->
<span class="badge">Uso diario • 2 / 2</span>

# Arranque en un comando y compromisos

<div class="two-cols">
<div>

### Conectar cualquier repo

```bash
$ just -f agentic/Justfile bootstrap --init-notes
```

- Enlaza `AGENTS.md`, registra skills y crea `project/` sin rastreo
- **`agentic/`** se mantiene genérico entre repositorios
- **`docs/NOTES.md`** y **`TESTING_NOTES.md`** guardan reglas y tests del proyecto

</div>
<div>

### Compromisos conscientes
- **Especificar vs rehacer:** minutos al inicio ahorran horas de commits enredados
- **Planes locales fuera de Git:** historial limpio; lo duradero va a `ARCHITECTURE.md`
- **Sin enlaces a propuestas en `docs/`:** hechos directos + hashes cortos de commit
- **Circuit breaker y revisión profunda:** cambian velocidad bruta por autonomía fiable

</div>
</div>

<!--
Conectar agentic a un repositorio toma un solo comando bootstrap idempotente. Cada salvaguarda tiene un coste real, pero mueve el esfuerzo humano donde más rinde: elegir cortes, validar la realidad y cerrar contratos claros.
-->
