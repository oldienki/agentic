<!-- _class: compact -->
<span class="badge">Подключение и границы</span>

# Общие правила vs правила проекта

<div class="two-cols">
<div>

### Подключение в одну команду

```bash
$ just -f agentic/Justfile bootstrap --init-notes
[ok] Linked AGENTS.md -> agentic/AGENTS.md
[ok] Registered skills in .agents/skills.json
[ok] Linked 12 skills into .claude/skills/
[ok] Created starter docs/NOTES.md
```

- Нужны только `git`, `python3` (3.11+) и `just`
- Docker требуется лишь для презентаций, DeepDive и Ghidra

</div>
<div>

### Чистое разделение репозиториев
- **`agentic/`** — общие воркфлоу, шаблоны, 5 языковых гайдов и скиллы
- **`docs/NOTES.md`** — проектные переопределения и правила сборки
- **`docs/TESTING_NOTES.md`** — тиры тестов, стенды и тайминги
- **`docs/ARCHITECTURE.md`** — актуальная карта системы (`REARCHITECT.md`)

</div>
</div>

<!--
Общие правила в agentic/ не форкают под особенности проекта. Идемпотентная команда bootstrap создаёт симлинк AGENTS.md, подключает все 12 скиллов, готовит локальный каталог project/ и оставляет проектные переопределения в docs/NOTES.md.
-->
