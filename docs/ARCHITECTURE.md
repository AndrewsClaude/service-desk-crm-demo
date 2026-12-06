# ServiceDesk CRM — Архитектура

Документ описывает архитектуру демонстрационного MVP и соответствует текущему коду в `backend/` и `frontend/`. При изменении кода документ обновляется вместе с ним.

## 1. Контекст и границы

- Продукт — **локально запускаемый демонстрационный MVP** CRM сервисного центра (не SaaS, не публичный сервер, не нативное приложение).
- Один пользовательский origin: `http://localhost:5173` (nginx раздаёт SPA и проксирует `/api` в backend). Backend опубликован на `127.0.0.1:8000` только для Swagger; PostgreSQL — только внутри сети Docker.
- Три роли: `director`, `manager`, `master`. Права и бизнес-правила проверяются **только на backend**; frontend скрывает элементы, но защитой не является.
- Постоянное хранилище — PostgreSQL 16 в контейнере; данные и фото переживают перезапуск контейнеров (named volumes). `docker compose down -v` данные уничтожает — предупреждение в README.
- Вне границ MVP: SMS/мессенджеры, эквайринг, бухгалтерия, микросервисы, публичный портал, автоматические заказы поставщикам, многоскладской учёт, прогнозирование, сложный документооборот (ТЗ §15).

## 2. Технологический стек (фиксирован)

| Слой | Технологии |
|---|---|
| Frontend | React 19, TypeScript, Vite, React Router, TanStack Query v5, react-hook-form + zod, Tailwind CSS (токены в CSS-переменных), date-fns |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 (sync) + psycopg 3, Alembic, Argon2id (`argon2-cffi`), Jinja2, pytest + httpx |
| Данные | PostgreSQL 16, данные в named volume `pgdata` |
| Инфраструктура | Docker Compose, nginx (статика SPA + прокси `/api`), переменные окружения |

Стек не меняется без согласования с владельцем (ТЗ §0, §2).

## 3. Компоненты и поток запроса

```
Браузер (SPA, http://localhost:5173)
   │ fetch: credentials: "include", Content-Type: application/json,
   │        X-Requested-With: XMLHttpRequest
   ▼
nginx (контейнер frontend)
   ├─ /        → статика SPA, fallback на index.html (deep links)
   └─ /api/*   → proxy_pass http://backend:8000
                   ▼
FastAPI router (тонкий: схема Pydantic, RBAC-зависимость)
                   ▼
service (бизнес-правила, транзакция, аудит, идемпотентность)
                   ▼
SQLAlchemy-модели / запросы (sync) → PostgreSQL 16
```

Почему nginx-прокси: SPA и API на одном origin, поэтому cookie сессии работает без CORS и без `SameSite=None`. В dev-режиме (Vite HMR + `uvicorn --reload`, отдельная инструкция README) CORS разрешён только для `FRONTEND_ORIGIN`.

## 4. Backend: слои и модули

- **Модульный монолит.** Feature-модули: `auth`, `users`, `clients`, `devices`, `orders`, `estimates`, `inventory`, `finance`, `attachments`, `documents`, `analytics`, `audit`, `seed`.
- **Слои:** `router` (разбор запроса, зависимости, HTTP-коды) → `service` (правила, транзакция, запись аудита) → `db/models` (ORM) → PostgreSQL. Роутер не содержит бизнес-логики; одно правило не дублируется в двух эндпоинтах.
- **Общие модули** `app/core/`: `config` (Pydantic Settings), `db` (engine/session), `security` (Argon2id, токены), `deps` (`get_current_user`, `require_roles`), `errors` (`AppError` и подклассы), `pagination`, `money`.
- **Ошибки:** единый конверт `{"error": {"code", "message", "details"}}`. Обработчики FastAPI: `AppError` → его `status_code`; `RequestValidationError` → 422 с `details` по полям; необработанное исключение → 500 с нейтральным текстом без трассировки и секретов.
- **HTTP-коды:** 400 нарушение бизнес-правила, 401 нет/истекла сессия, 403 недостаточно прав роли, 404 объект не найден или чужой для мастера, 409 конфликт состояния/остатка/повтор, 422 ошибка схемы, 500 внутренняя ошибка.
- **Конфигурация** — только переменные окружения; `.env` в `.gitignore`, `.env.example` без значений. Секретов в коде и в логах нет.

## 5. Аутентификация и сессии

- Логин: `username` + пароль (`POST /api/auth/login`). Пароль — Argon2id; проверка через `verify_password`. Ошибка входа не указывает, что именно неверно (401 `invalid_credentials`).
- Сессия — **серверная**, таблица `sessions`. В cookie `sd_session` кладётся случайный токен (32 байта, `secrets.token_urlsafe`), в БД — только `sha256(token)`. Cookie: `HttpOnly`, `SameSite=Lax`, `Path=/`, `Max-Age` из `SESSION_TTL_HOURS` (по умолчанию 12 ч), `Secure=false` для localhost. JWT в localStorage не используется.
- `get_current_user` ищет сессию по хешу, требует `revoked_at IS NULL` и `expires_at > now()`, иначе 401. `last_seen_at` обновляется не чаще раза в 5 минут (без записи на каждый запрос).
- `POST /api/auth/logout` отзывает текущую сессию; повторный запрос со старым cookie → 401. Смена пароля отзывает все прочие сессии пользователя.
- CSRF-защита локального однопользовательского сценария: `SameSite=Lax` + обязательные `Content-Type: application/json` и `X-Requested-With: XMLHttpRequest` для всех мутаций (и для multipart-загрузки — заголовок обязателен). Ограничение зафиксировано в документации; для публичного развёртывания требуется отдельная оценка (ТЗ §20).

## 6. Авторизация: RBAC и объектный доступ

- `require_roles(*roles)` — грубая проверка роли, 403 `forbidden`.
- Объектные проверки в сервисах: `assert_order_access(order, user)` — мастер видит только заявки с активным назначением, иначе 404 (существование чужой заявки не раскрывается). Аналогично клиент/устройство мастера — только из его назначенных заявок.
- Матрица и переходы статусов — `docs/ROLES.md`; она же источник `src/lib/permissions.ts` на frontend (только видимость).
- Закупочные цены, себестоимость, маржа и финансовая аналитика мастеру недоступны ни в API, ни в UI.

## 7. Транзакции и конкурентный доступ

- Одна транзакция на мутирующий запрос (`Session` из зависимости, `commit` в сервисе, `rollback` при исключении).
- Критические операции читают-меняют строку под `SELECT ... FOR UPDATE`: подтверждение списания (`parts`, `order_parts`), платёж и возврат (`repair_orders`, `payments`), смена статуса (`repair_orders`).
- Остаток не может стать отрицательным: `CHECK (quantity_on_hand >= 0)` в БД + проверка в сервисе под блокировкой; нарушение → 409 `insufficient_stock`.
- Переход статуса выполняется одним `UPDATE ... WHERE status = :expected`; при 0 строк — 409 `invalid_transition` (заявка уже в другом состоянии).
- Повторная операция не создаёт второе движение: `UNIQUE (stock_movements.order_part_id)` + проверка статуса `pending → approved`.

## 8. Идемпотентность

- Таблица `idempotency_keys`, `UNIQUE (user_id, endpoint, key)`, хранит `request_hash` и сохранённый ответ.
- Обязательный заголовок `Idempotency-Key` (UUID) для `POST /orders/{id}/payments`, `POST /payments/{id}/refunds`, `POST /stock/receipts`.
- Повтор с тем же ключом и тем же телом возвращает сохранённый ответ (200) без новой операции; тот же ключ с другим телом → 409 `idempotency_conflict`.
- Подтверждение списания дополнительно защищено переходом `pending → approved` и `UNIQUE (order_part_id)`.

## 9. Деньги

- В БД — `NUMERIC(12,2)`, в Python — `Decimal`, в Pydantic — `Decimal`; `float` для сумм запрещён. Округление — `quantize(Decimal("0.01"), ROUND_HALF_UP)`.
- `paid_total = payments_total − refunds_total ≥ 0`, `balance = approved_total − paid_total`; лимит по чистой оплате `paid_total ≤ approved_total`. Формулы и инварианты — `docs/DATABASE.md` §6.
- Платёж и возврат не редактируются и не удаляются: исправление — только новой записью.

## 10. Файлы (фотографии)

- `POST /api/orders/{id}/attachments` — multipart; допускаются JPEG/PNG/WebP, ≤ 10 МБ (`MAX_UPLOAD_MB`), ≤ 10 файлов на заявку.
- Запись: временный файл в `UPLOADS_DIR` → `os.replace` в `{uuid4}.{ext}`; метаданные (включая `sha256`, `size_bytes`, `content_type`) — в `attachments`.
- Отдача только через `GET /api/attachments/{id}/file` с проверкой доступа к заявке; статикой каталог не раздаётся. В Docker `UPLOADS_DIR` — named volume `uploads`.

## 11. Документы

- Jinja2-шаблоны `documents/templates/receipt.html` (квитанция о приёме) и `act.html` (акт выполненных работ).
- `GET /api/orders/{id}/documents/receipt|act` возвращает готовый HTML (200, `text/html`); печать/PDF — кнопкой «Печать / Сохранить PDF» через `window.print()` и print-CSS A4. Сторонняя PDF-библиотека не используется.
- Квитанция доступна после приёма; акт — после статуса `ready`/`issued`. Данные берутся из заявки, работ, деталей и финансов.

## 12. Аудит

- `audit_logs` — append-only, без эндпоинтов изменения/удаления; запись в той же транзакции, что и действие.
- Критические действия: вход/выход, управление сотрудниками, смена статуса, повторное открытие, назначение/снятие мастера, утверждение/отклонение оценки, запрос/подтверждение/отклонение списания, поступление, платёж, возврат, загрузка/удаление фото.
- В `payload` нет паролей, токенов и хешей; обычный пользователь историю не переписывает.

## 13. Frontend

- Слои: `api/` (типизированный `apiFetch`, `ApiError`, эндпоинты по доменам) → `features/<домен>/` (страницы, хуки TanStack Query, формы) → `components/ui` (собственная дизайн-система).
- Серверное состояние — только TanStack Query (кэш, инвалидация после мутаций); глобального стора нет.
- Роутинг — React Router: защищённый layout, `GET /api/auth/me`, редирект на `/login?next=...`, проверка `403/404` на каждой странице.
- Ошибки API превращаются в `ApiError` и показываются по-русски (тост + ошибки полей из `details`). Кнопки мутаций на время запроса блокируются (`loading`).
- Дизайн: светлая тема, тёмно-синие/графитовые акценты, 8-px сетка, системный шрифт + Inter, статусы бейджами, таблицы с липкой шапкой; ≤ 768 px — карточки вместо таблиц, навигация в выдвижном меню.
- Обязательные состояния экранов: загрузка, пусто, ошибка, успех, валидация, подтверждение опасного действия, нет прав.

## 14. Окружение и запуск

- `docker compose up --build` → `http://localhost:5173`; backend `127.0.0.1:8000/api/health` → `{"status":"ok","db":"ok"}`, Swagger `/docs` только на loopback.
- Сервисы: `db` (postgres:16, healthcheck `pg_isready`, volume `pgdata`), `backend` (entrypoint: `alembic upgrade head` → uvicorn, volume `uploads`, `depends_on: db healthy`), `frontend` (multi-stage build → nginx, `${FRONTEND_PORT:-5173}:80`, proxy `/api` → `backend:8000`).
- Порты параметризованы: `FRONTEND_PORT`, `BACKEND_PORT`, `DB_PORT`. Переменные: `DATABASE_URL`, `SECRET_KEY`, `SESSION_TTL_HOURS`, `UPLOADS_DIR`, `FRONTEND_ORIGIN`, `POSTGRES_*`, `SEED_DEFAULT_PASSWORD`, `MAX_UPLOAD_MB`, `MAX_ATTACHMENTS_PER_ORDER`.
- Рестарт `db`/`backend` не теряет данные; `docker compose down -v` уничтожает `pgdata` и `uploads` (предупреждение в README).

## 15. Ограничения и известные компромиссы

- Один компьютер, нет горизонтального масштабирования, нет фоновых воркеров и очередей.
- CSRF-защита достаточна для localhost-сценария, но не заявлена как защита публичного сервера (ТЗ §10, §20).
- `Secure=false` у cookie допустим только для локального HTTP.
- Нет автоматических уведомлений, закупок и интеграций; «выручка» — сумма зафиксированных сотрудником оплат, а не банковская транзакция.

## 16. Связанные документы

`docs/DATABASE.md` (схема, инварианты, формулы), `docs/ROLES.md` (матрица, переходы), `docs/SCREENS.md` (маршруты, состояния), `docs/API.md` (контракты), `docs/MVP_SCOPE.md` (границы объёма), `docs/ACCEPTANCE_CRITERIA.md` (32 проверки).
