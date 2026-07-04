# Развёртывание qa-agent на Mac Studio

## 1. Чек-лист GCP (что должно быть, проверьте по порядку)

Нужен один GCP-проект. Проверка — в [console.cloud.google.com](https://console.cloud.google.com):

- [ ] **Проект GCP** создан, billing подключён (`Billing → Linked billing account`).
- [ ] **Включены API** (`APIs & Services → Enabled APIs`):
  - [ ] Google Chat API
  - [ ] Cloud Pub/Sub API
  - [ ] Vertex AI API — только если Gemini через Vertex; для ключа AI Studio не нужно.
- [ ] **Ключ Gemini**: либо API-ключ [AI Studio](https://aistudio.google.com/apikey) (проще),
      либо Vertex AI (тогда сервис-аккаунту нужна роль `roles/aiplatform.user`).
- [ ] **Pub/Sub**: создан topic (например `qa-agent-chat`) и **pull**-subscription к нему
      (например `qa-agent-chat-sub`).
- [ ] Топику выдано право публикации для Chat:
      principal `chat-api-push@system.gserviceaccount.com`, роль `roles/pubsub.publisher`.
- [ ] **Сервис-аккаунт агента** создан, роли:
  - [ ] `roles/pubsub.subscriber` на подписку;
  - [ ] JSON-ключ скачан → путь в `GOOGLE_APPLICATION_CREDENTIALS`.
- [ ] **Chat app** создан (`Google Chat API → Configuration`):
  - [ ] App name/avatar/description заполнены;
  - [ ] Connection settings: **Cloud Pub/Sub**, указан ваш topic;
  - [ ] Visibility: доступен нужным пользователям/спейсам workspace;
  - [ ] Бот добавлен в тестовый спейс.

## 2. Установка на Mac Studio

```bash
sudo mkdir -p /opt/qa-agent && sudo chown $USER /opt/qa-agent
git clone <repo-url> /opt/qa-agent && cd /opt/qa-agent
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev,tms-mcp]'
cp .env.example .env   # заполнить значения
pytest                  # проверка
```

Локальная отладка агентов без триггеров:

```bash
source .venv/bin/activate && adk web .   # выбрать app "app"
```

## 3. launchd-сервис

```bash
cp deploy/com.qaagent.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.qaagent.plist
launchctl list | grep qaagent          # проверить, что запустился
tail -f /opt/qa-agent/data/agent.log
```

Примечание: launchd не читает `.env` — либо перечислите переменные в
`EnvironmentVariables` плиста, либо запускайте через обёртку-скрипт с `source .env`.

## 4. Смоук-тест

1. Напишите боту в спейсе: `что ты умеешь?` — должен ответить в тред.
2. `поставь задачу: каждый понедельник в 9 утра пиши сюда "ping"` → `list_schedules` через
   команду «что у тебя по расписанию?».
3. `сгенерируй тест-кейсы по задаче <ключ>` (на этапе 0 ТМС — мок, кейсы создадутся в моке).
