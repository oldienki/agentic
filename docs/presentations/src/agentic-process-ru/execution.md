<!-- _class: compact -->
<span class="badge">Реализация • Шаг 1 / 2</span>

# Внутри `/implement`: гейты и защита

<div class="two-cols">
<div>

### Дисциплинированный цикл задач
1. **Preflight (фазы 0–1):** ветка, базовые тесты и свежесть валидации
2. **Локальный план (фаза 2):** один активный `project/PLAN_*.md` на ветку
3. **Исполнение (фазы 3–4):** код + **Testing Triad** (Happy, Edge, Negative) + атомарный коммит
4. **Гейты:** *Fast* (пакет) → *Dependency* (смежные модули) → *Final* (весь проект)

</div>
<div>

### Жёсткие предохранители
<div class="callout warn">
<strong>Circuit Breaker:</strong> Стоп, статус <code>blocked</code> и запрос пользователю после <strong>2 неудачных попыток</strong> фикса задачи или <strong>2 итераций ревью</strong>.
</div>

<div class="callout ok">
<strong>Восстановление контекста:</strong> Новая сессия продолжает работу с последней незавершённой задачи в <code>project/PLAN_*.md</code>.
</div>

</div>
</div>

<!--
Локальные планы в неиндексируемом project/ не засоряют историю Git, но полностью переживают сбросы контекстного окна. Сбои окружения и базовых тестов классифицируются отдельно и не тратят лимит в 2 попытки.
-->

---

<!-- _class: compact -->
<span class="badge">Реализация • Шаг 2 / 2</span>

# Ролевое ревью и живой диалог

<div class="two-cols">
<div>

### Пример реальной сессии
```text
User:  /validate slidecast_pack_and_viewer
Agent: Проверил код: 3 правки внесены,
       записан sha256:25a8a49389c6.
User:  /implement
Agent: 4 коммита + Triad-тесты зелёные.
       Ревью фазы 5 нашло небезопасный lang
       и пробел в SVG-санитайзере -> исправлено.
       Архивировано в docs/proposals/done/.
```

</div>
<div>

### Автоматическая проверка гигиены
```bash
$ just -f agentic/Justfile lint-docs
0 error(s), 0 warning(s)
```

- **3 этапа ревью:** `REVIEW_PLAN` → `INTERMEDIATE` → `FINAL_REVIEW`
- **Роли специалистов:** Security, Concurrency, Process Safety, Systems Architect
- Параллельные субагенты (`REVIEW_AGENTS.md`) снимают предвзятость

</div>
</div>

<!--
Однопроходное саморевью редко ловит тонкие баги на стыках модулей. Разделение на специализированные роли и независимый контекст субагентов находит реальные дефекты безопасности и граничных условий, а agentic-lint.py контролирует свежесть спеков и чистоту ссылок.
-->
