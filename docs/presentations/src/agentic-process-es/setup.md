<!-- _class: compact -->
<span class="badge">Configuración y límites</span>

# Reglas genéricas vs reglas del proyecto

<div class="two-cols">
<div>

### Bootstrap en un comando

```bash
$ just -f agentic/Justfile bootstrap --init-notes
[ok] Linked AGENTS.md -> agentic/AGENTS.md
[ok] Registered skills in .agents/skills.json
[ok] Linked 12 skills into .claude/skills/
[ok] Created starter docs/NOTES.md
```

- Solo requiere `git`, `python3` (3.11+) y `just`
- Docker solo se usa para presentaciones, DeepDive o Ghidra

</div>
<div>

### Frontera limpia entre repositorios
- **`agentic/`** — flujos genéricos, plantillas, 5 guías de lenguaje y skills
- **`docs/NOTES.md`** — reglas locales y comandos de build/test del host
- **`docs/TESTING_NOTES.md`** — niveles de pruebas, suites y tiempos
- **`docs/ARCHITECTURE.md`** — mapa verificado del sistema (`REARCHITECT.md`)

</div>
</div>

<!--
No edites agentic/ para codificar particularidades de un proyecto. El comando bootstrap crea el enlace simbólico AGENTS.md, registra los 12 skills, prepara project/ sin versionar y deja los overrides en docs/NOTES.md.
-->
