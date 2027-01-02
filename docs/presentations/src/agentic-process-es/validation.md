<!-- _class: compact -->
<span class="badge">Validación previa al código</span>

# Etapa 3: probar la propuesta antes de programar

<div class="two-cols">
<div>

### Auditoría en tres frentes (`VALIDATE.md`)
- **Hechos en el código:** verificar rutas, símbolos, llamadores y toolchain real
- **Conflictos:** coherencia interna, otras propuestas activas, planes en `project/` y `docs/NOTES.md`
- **Riesgos ocultos:** concurrencia, migraciones, fallos parciales, roturas silenciosas y huecos de tests

</div>
<div>

### Control de vigencia

<div class="callout">
<strong>Validation Record:</strong> Sella el commit verificado y una <strong>huella SHA256 del texto</strong> al final de la propuesta.
</div>

- Varias propuestas pueden esperar juntas en `docs/proposals/`
- Antes de programar, `agentic-lint.py` avisa si nuevos commits alteraron archivos citados

</div>
</div>

<!--
Validation nunca modifica código fuente. Detecta supuestos erróneos, llamadores olvidados y colisiones entre propuestas cuando corregir toma minutos en Markdown en lugar de horas deshaciendo commits.
-->
