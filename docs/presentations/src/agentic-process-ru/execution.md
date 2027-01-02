<!-- _class: compact -->
<span class="badge">Автономная работа • 1 / 2</span>

# Этап 4: автономный Workflow и предохранители

<div class="two-cols">
<div>

### Цикл на диске (`WORKFLOW.md`)
- **Внешняя память:** один `active` локальный `project/PLAN_*.md` на ветку переживает сброс контекста
- **Testing Triad:** в каждой кодовой задаче **Happy Path**, **Edge Cases** и **Negative Cases**
- **Гейты (`TESTING_NOTES.md`):** *Fast* (пакет) → *Dependency* (зависимые модули) → *Final* (весь проект)
- **Атомарный коммит:** строго файлы задачи, проверка на лишние правки и секреты

</div>
<div>

### Жёсткие тормоза

<div class="callout warn">
<strong>Circuit Breaker:</strong> После <strong>2 неудачных попыток фикса</strong> агент останавливается, ставит <code>blocked</code>, пишет лог и зовёт человека.
</div>

- Сбои baseline, окружения, зависимостей и флейки отделены и не тратят лимит попыток
- Тесты на железе или с привилегиями всегда требуют подтверждения

</div>
</div>

<!--
Локальный план в project/ позволяет новой сессии сразу продолжить с незавершённой задачи. Гейты запускают реальный тестовый инструментарий проекта из docs/TESTING_NOTES.md, а circuit breaker обрывает бесконечные циклы правок.
-->

---

<!-- _class: compact -->
<span class="badge">Автономная работа • 2 / 2</span>

# Ролевое код-ревью и закрытие цикла

```mermaid
flowchart LR
    Diff["Diff плана<br/>base..HEAD"] --> RP["1. REVIEW_PLAN<br/>Разбор по ролям"]
    RP --> IR["2. INTERMEDIATE<br/>Чеклисты ролей"]
    IR --> FR["3. FINAL_REVIEW<br/>Синтез и эскалация"]
    FR -->|"Critical / Warn"| Fix["Короткий фикс<br/>До 2 итераций"]
    Fix --> FR
    FR -->|"APPROVE"| Arch["Final Gate<br/>Архив и Sync"]
```

- **Роли под язык** (Rust, Go, Python, F#, Bash): Concurrency, Unsafe, Process Safety, Systems Architect и др.
- **Эскалация серьёзности:** две роли поставили `WARNING` одному участку → автоматический `CRITICAL`
- **Параллельные субагенты (`REVIEW_AGENTS.md`):** свежий контекст убирает предвзятость автора
- **Финал:** Final gate на `HEAD`, архив `DONE_*.md` и `proposals/done/`, обновление `ARCHITECTURE.md` и `Sketch`

<!--
Обычное саморевью в один проход пропускает тонкие дефекты. Фаза 5 проводит трёхэтапное ролевое ревью всего diff, чинит находки коротким циклом доработки и синхронизирует живую архитектуру с эскизом.
-->
