# qa-agent

Агентская сеть уровня «senior mobile QA» на **Google ADK (Python) + Gemini** для мобильного
приложения (Flutter + натив Swift/Kotlin). Стек автоматизации: Appium + Kotlin + Selenide
(Maven, TestNG). Интеграции: Jira, самописный ТМС, GitLab, Google Chat.

## Что умеет (целевые сценарии)

| Команда в Google Chat | Агент |
|---|---|
| «сгенерируй тест-кейсы по PROJ-123» | test_designer → кейсы в ТМС |
| «напиши автотест на кейс TMS-456 и прогони» | aqa_codegen → цикл generate→run→fix → MR |
| «сделай из этого треда задачу в джиру» | task_manager → Jira issue |
| «сравни кейс TMS-456 с кодом» | consistency_checker → diff-отчёт |
| «какое покрытие у блока авторизации?» / «сверь ТМС с кодом» | coverage_analyst |
| «каждый вторник в 10 сверяй ТМС с кодом и пиши сюда» | task_manager → APScheduler |

Триггеры: Google Chat (Pub/Sub pull), Jira (JQL-поллинг, этап 2), расписание (APScheduler).
Все задачи сериализуются через SQLite-очередь — симуляторы на Mac Studio общий ресурс.

**Обучение на ошибках**: агенты обязаны вызывать `recall_lessons` перед задачей и
`record_lesson` после починки своих ошибок (авто-уроки из цикла правок + фидбек людей
из чата). Хранилище — `app/memory.py`.

## Архитектура

```
Google Chat ──Pub/Sub pull──┐
Jira (JQL poll) ────────────┤  Очередь (SQLite)      Mac Studio M3
APScheduler ────────────────┴──► worker ──► qa_orchestrator (Gemini Flash)
                                             ├── test_designer      (Pro)
                                             ├── aqa_codegen        (Pro; run_tests: Maven+TestNG+Appium)
                                             ├── coverage_analyst   (Pro)
                                             ├── consistency_checker(Pro)
                                             └── task_manager       (Flash; Chat-треды, расписание)
                      MCP (McpToolset): Atlassian(Jira) / GitLab / tms-mcp (свой, FastMCP)
                      Локальные тулы: chat, test_runner, scheduler, memory (уроки)
```

## Быстрый старт (локально, без кредов)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev,tms-mcp]'
cp .env.example .env            # достаточно GOOGLE_API_KEY для отладки
pytest                          # юнит-тесты (очередь, память, парсер TestNG, триггер)
adk web .                       # выбрать app "app" — чат с оркестратором; ТМС — мок
```

Полный сервис (все триггеры): `python -m app.main`.
Развёртывание на Mac Studio и чек-лист GCP: **deploy/setup.md**.

## Структура

```
app/
  main.py            # entrypoint: триггеры + воркер очереди
  runner.py          # прогон задачи через ADK Runner (сессии = треды чата)
  task_queue.py      # SQLite-очередь
  memory.py          # уроки (обучение на ошибках)
  mcp_config.py      # McpToolset: Jira / GitLab / ТМС
  agents/            # оркестратор + 5 суб-агентов
  prompts/           # промпты (персона + роли), md
  tools/             # chat, scheduler, test_runner, memory_tools
  triggers/          # chat_pubsub (Pub/Sub pull), jira_poller (этап 2)
tms-mcp/             # свой MCP-сервер ТМС (мок-бэкенд до подключения API)
deploy/              # launchd plist + setup.md (чек-лист GCP)
eval/                # ADK evalsets (этап 4)
tests/               # pytest
```

## Дорожная карта

- **Этап 0 (готово)** — скелет: агенты, промпты, очередь, память, планировщик,
  Pub/Sub-листенер, tms-mcp (мок), тесты, deploy-инструкции.
- **Этап 1** — чат end-to-end: реальный Chat app, Jira-задачи из тредов, расписание, деплой.
- **Этап 2** — Jira-поллер; coverage_analyst/consistency_checker на реальных данных
  (tmid-парсер, подключение ТМС к tms-mcp).
- **Этап 3** — aqa_codegen с реальным прогоном на Mac Studio (testng.xml, Appium),
  MR в GitLab; правила проекта из ваших правил AI-ревью → `rules/test_conventions.md`.
- **Этап 4** — eval-наборы, метрики (доля принятых кейсов, зелёные с первой итерации),
  трейсинг.
