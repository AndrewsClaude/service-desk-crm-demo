# Команды проверок и обслуживания

Все команды выполняются из корня репозитория. Приложение, тесты и база работают в Docker Compose.

## Запуск

```bash
cp .env.example .env
docker compose up --build
```

Приложение — http://localhost:5173, Swagger — http://localhost:8000/docs.

```bash
curl -fsS http://localhost:8000/api/health
```

## Backend-тесты

Полный набор (около 6,5 минут):

```bash
docker compose exec backend python -m pytest tests -q
```

Работают обе формы запуска: HTML-шаблоны квитанции и акта включены в `package-data` (`backend/pyproject.toml`), поэтому `pytest` находит их и в пакете из `site-packages`, и в копии из рабочего каталога.

Один файл или один тест:

```bash
docker compose exec backend python -m pytest tests/test_inventory.py -q
docker compose exec backend python -m pytest tests/test_inventory.py -q -k "test_receipt_increases_stock"
```

Тесты используют отдельную базу `servicedesk_test`: `conftest.py` создаёт её, применяет миграции и очищает только её. Рабочая база `servicedesk` не затрагивается.

## Frontend

```bash
cd frontend && npm ci        # при чистом клоне
cd frontend && npm run build
```

`npm run build` выполняет `tsc --noEmit` и `vite build`. Отдельного frontend-фреймворка тестов в проекте нет.

## Docker

```bash
docker compose ps
docker compose logs backend --tail=30
docker compose restart backend
docker compose down
```

Пересобирать `frontend` нужно после UI-правок: контейнер раздаёт собранный SPA через nginx, HMR там нет.

## База данных

```bash
docker compose exec db psql -U servicedesk -d servicedesk -c "SELECT number, status FROM repair_orders ORDER BY id DESC LIMIT 5;"
docker compose exec backend alembic upgrade head
```

## Демонстрационные данные

```bash
docker compose exec backend python -m app.modules.seed
```

Seed идемпотентен: повторный запуск не создаёт дублей.

## Smoke-проверка API

```bash
bash scripts/demo_smoke.sh
```

Скрипт создаёт демонстрационных клиентов, устройства, заявки, детали и платежи; существующие данные он не удаляет.

## Резервное копирование и восстановление

```bash
bash scripts/backup.sh
bash scripts/verify_restore.sh backups/db_<timestamp>.dump
bash scripts/restore.sh backups/db_<timestamp>.dump
```

Подробности и порядок проверки — `docs/BACKUP.md`.

## Демонстрационные учётные записи

`director`, `manager`, `master`; пароль — значение `SEED_DEFAULT_PASSWORD` из `.env`.
