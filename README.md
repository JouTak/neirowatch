# neirowatch

Автоматическое AI-ревью pull request'ов для GitHub-организации JouTak.
Использует OnlySq API и GitHub org webhook. При каждом обновлении PR бот **обновляет** свой комментарий (не дублирует).

## Быстрый старт

```bash
cp .env.example .env
# Заполни .env своими токенами и сгенерируй секрет:
openssl rand -hex 32  # → вставь в WEBHOOK_SECRET

docker compose up -d --build
curl http://localhost:8099/health
# → {"status":"ok","model":"qwen2.5-coder-32b-instruct"}
```

## Настройка GitHub Org Webhook

`https://github.com/organizations/JouTak/settings/hooks` → **Add webhook**

| Поле | Значение |
|---|---|
| Payload URL | `http://ВАШ_IP:8099/webhook` |
| Content type | `application/json` |
| Secret | значение `WEBHOOK_SECRET` из `.env` |
| Events | Pull requests only |
| Active | ✓ |

## Смена модели

```bash
# В .env:
ONLYSQ_MODEL=deepseek-r1

docker compose restart neirowatch
```

## Тесты

```bash
pip install -r requirements-dev.txt
pytest
```

## Логи

```bash
docker compose logs -f neirowatch
```

## Переменные окружения

| Переменная | Обязательная | Описание |
|---|---|---|
| `GITHUB_TOKEN` | ✓ | GitHub PAT (repo scope) |
| `ONLYSQ_TOKEN` | ✓ | OnlySq API token |
| `WEBHOOK_SECRET` | ✓ | Мин. 20 символов. Генерация: `openssl rand -hex 32` |
| `ONLYSQ_MODEL` | — | Модель (default: `qwen2.5-coder-32b-instruct`) |
| `MAX_DIFF_CHARS` | — | Лимит символов диффа (default: `12000`) |
