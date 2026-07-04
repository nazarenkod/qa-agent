# tms-mcp — MCP-сервер для самописного ТМС

Тонкий MCP-сервер (FastMCP, stdio) с четырьмя инструментами:
`search_cases`, `get_case`, `create_case`, `update_case`.

## Режимы

- **Мок (по умолчанию)** — без `TMS_BASE_URL` работает in-memory-бэкенд с примером кейса;
  достаточно для отладки агентов через `adk web`. Ответы содержат `"mock": true`.
- **Реальный ТМС** — задать `TMS_BASE_URL` и `TMS_API_TOKEN` и реализовать
  `RealTmsBackend` (методы 1:1 с `MockTmsBackend`) по REST-контракту вашего ТМС.

## Подключение к другим MCP-клиентам

Сервер stdio-совместимый, пример конфигурации:

```json
{
  "mcpServers": {
    "tms": {
      "command": "python3",
      "args": ["/path/to/qa-agent/tms-mcp/server.py"],
      "env": {"TMS_BASE_URL": "...", "TMS_API_TOKEN": "..."}
    }
  }
}
```
