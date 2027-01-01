<!-- _class: compact -->
<span class="badge">Ejecución • Paso 1 / 2</span>

# Dentro de `/implement`: puertas y frenos

<div class="two-cols">
<div>

### Bucle disciplinado de tareas
1. **Preflight (fases 0–1):** rama, pruebas base y frescura de validación
2. **Plan local (fase 2):** un único `project/PLAN_*.md` activo por rama
3. **Ejecución (fases 3–4):** código + **Testing Triad** (Happy, Edge, Negative) + commit atómico
4. **Puertas:** *Fast* (paquete) → *Dependency* (módulos vecinos) → *Final* (todo el repo)

</div>
<div>

### Barreras estrictas
<div class="callout warn">
<strong>Circuit Breaker:</strong> Detener, marcar <code>blocked</code> y consultar al usuario tras <strong>2 intentos fallidos</strong> en una tarea o <strong>2 iteraciones de revisión</strong>.
</div>

<div class="callout ok">
<strong>Recuperación de contexto:</strong> Una sesión nueva retoma exactamente desde la última tarea pendiente en <code>project/PLAN_*.md</code>.
</div>

</div>
</div>

<!--
Los planes locales viven en project/ fuera de Git para no ensuciar el historial y a la vez sobrevivir límites de contexto. Los fallos de entorno o línea base se clasifican aparte para no consumir los 2 reintentos de implementación.
-->

---

<!-- _class: compact -->
<span class="badge">Ejecución • Paso 2 / 2</span>

# Revisión por roles y flujo real

<div class="two-cols">
<div>

### Diálogo de sesión real
```text
User:  /validate slidecast_pack_and_viewer
Agent: Código auditado: 3 avisos resueltos,
       sellado sha256:25a8a49389c6.
User:  /implement
Agent: 4 commits + pruebas Triad en verde.
       Revisión fase 5 halló lang inseguro y
       hueco SVG -> corregido con pruebas.
       Archivado en docs/proposals/done/.
```

</div>
<div>

### Verificación automática de higiene
```bash
$ just -f agentic/Justfile lint-docs
0 error(s), 0 warning(s)
```

- **3 etapas:** `REVIEW_PLAN` → `INTERMEDIATE` → `FINAL_REVIEW`
- **Roles especialistas:** Security, Concurrency, Process Safety, Systems Architect
- Subagentes paralelos (`REVIEW_AGENTS.md`) eliminan el sesgo de confirmación

</div>
</div>

<!--
Pedir una autorrevisión en un solo paso suele omitir defectos sutiles en fronteras. La revisión multipaso por roles especialistas detecta fallos reales de seguridad y arquitectura, y agentic-lint.py vigila la frescura de las validaciones y la ausencia de enlaces rotos.
-->
