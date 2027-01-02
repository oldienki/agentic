<!-- _class: compact -->
<span class="badge">Puntos de control • 1 / 2</span>

# Puntos de control humano: Sketch y Proposal

<div class="two-cols">
<div>

### Etapa 1: `Sketch` (dirección)
- Visión, principios, no-objetivos, topología
- **Roadmap por fases** de cortes independientes
- **Nunca se ejecuta directo** — barato de ajustar

</div>
<div>

### Etapa 2: `Proposal` (contrato)
- **Un corte** en `docs/proposals/<name>.md`
- Lee el código antes; solo pregunta lo **bloqueante**
- Fija alcance, archivos, compromisos, invariantes, tests

</div>
</div>

<div class="callout ok">
<strong>Frontera de entrega:</strong> Aprobar el <code>Proposal</code> es el control humano decisivo; lo siguiente corre de forma autónoma.
</div>

<!--
El mayor apalancamiento humano está en Sketch y Proposal. El boceto mantiene flexible el rumbo general y la propuesta cierra un contrato autocontenido para que cualquier sesión limpia implemente el corte con precisión.
-->

---

<!-- _class: compact -->
<span class="badge">Puntos de control • 2 / 2</span>

# Sincronizar con la realidad: Research

<div class="two-cols">
<div>

### Escalera de aislamiento (`RESEARCH.md`)
1. **Userspace del host** — pruebas de API y benchmarks en release
2. **Linux namespaces / Docker** — `veth`, `tc netem`, `nftables`, libc
3. **VM ligera / banco** — `virtme-ng`, QEMU/KVM, `kconfig`, hardware real

</div>
<div>

### Disciplina empírica
- Todo código desechable queda aislado en `project/research/<slug>/`
- **Control negativo / sanity** obligatorio antes de fiarse de métricas
- Estadísticas con `research.py stats` (mediana, p95/p99, CV%)
- Informe en `docs/research/<slug>.md` con veredicto (`feasible`, `conditional`, `infeasible`) y limpieza determinista

</div>
</div>

<!--
Cuando leer el código no basta para confirmar el comportamiento del SO, hardware, frameworks o latencia real, Research ejecuta un spike aislado para que la propuesta se base en hechos medidos y no en la memoria del modelo.
-->
