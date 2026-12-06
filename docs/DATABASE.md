# ServiceDesk CRM — База данных

Схема соответствует миграциям в `backend/alembic/versions/`. Любое изменение схемы — только через новую миграцию Alembic.

## 1. Соглашения

- PostgreSQL 16. Все суммы — `NUMERIC(12,2)` (`Decimal` в Python, никакого `float`).
- Время — `timestamptz`, хранение в UTC, отображение в локальной зоне браузера.
- Каждая таблица: `id BIGSERIAL PRIMARY KEY`, `created_at timestamptz NOT NULL DEFAULT now()`; `updated_at timestamptz NULL` — где запись редактируется (`users`, `clients`, `devices`, `repair_orders`, `repair_works`, `parts`).
- Внешние ключи — реальные, `ON DELETE RESTRICT` по умолчанию. Каскад только там, где указан явно (история статусов, вложения).
- Enum-типы PostgreSQL: `role`, `order_status`, `device_type`, `estimate_status`, `order_part_status`, `stock_movement_type`, `payment_method`.
- Удаление сущностей бизнеса не предусмотрено: `users`/`parts` — деактивация (`is_active = false`), клиенты/устройства/заявки не удаляются (ТЗ §15, §16 п.24–25).

## 2. Связи

```
clients 1—N devices          devices 1—N repair_orders
clients 1—N repair_orders
users (master) 1—N order_assignments N—1 repair_orders
repair_orders 1—N order_status_history, diagnostics, repair_works,
                 cost_estimates, order_parts, payments, refunds, attachments
payments 1—N refunds
parts 1—N stock_movements, order_parts
order_parts 1—0..1 stock_movements   (UNIQUE order_part_id)
users 1—N sessions, audit_logs (actor), idempotency_keys
```

## 3. Таблицы

| Таблица | Поля (тип) | Ограничения, индексы | Связи / удаление |
|---|---|---|---|
| `users` | `full_name`, `username UNIQUE`, `email NULL UNIQUE`, `password_hash`, `role` (`role`), `is_active bool DEFAULT true`, `specialization NULL` | индекс `(role)` | 1—N `sessions`, `repair_orders.created_by`, `order_assignments`, `repair_works.executor_id`; удаление — только деактивация |
| `sessions` | `token_hash UNIQUE`, `user_id`, `expires_at`, `revoked_at NULL`, `last_seen_at` | индекс `(user_id)` | FK `user_id → users ON DELETE CASCADE` |
| `clients` | `full_name`, `phone`, `email NULL`, `note NULL` | индекс `(phone)`; `phone` — обязательный, поиск дублей по телефону | 1—N `devices`, `repair_orders`; `ON DELETE RESTRICT` |
| `devices` | `client_id`, `type` (`device_type`), `brand`, `model`, `serial_number NULL`, `notes NULL` | индексы `(client_id)`, `(serial_number)` | FK `client_id → clients ON DELETE RESTRICT`; 1—N `repair_orders` |
| `repair_orders` | `number UNIQUE`, `client_id`, `device_id`, `reported_problem`, `intake_condition NULL`, `accessories NULL`, `status` (`order_status`) DEFAULT `new`, `created_by`, `accepted_at NULL`, `completed_at NULL`, `issued_at NULL`, `approved_total NUMERIC(12,2) NULL`, `cancel_reason NULL` | `CHECK (approved_total IS NULL OR approved_total >= 0)`; индексы `(status)`, `(client_id)`, `(created_at DESC)`; `number` — `SD-{YYYY}-{seq:06d}` | FK `client_id`, `device_id → ... RESTRICT`; устройство обязано принадлежать клиенту заявки (проверка сервиса) |
| `order_status_history` | `order_id`, `from_status NULL`, `to_status`, `changed_by`, `comment NULL` | индекс `(order_id, created_at)` | FK `order_id → repair_orders ON DELETE CASCADE`; FK `changed_by → users RESTRICT` |
| `order_assignments` | `order_id`, `master_id`, `assigned_by`, `unassigned_at NULL` | частичный уникальный индекс `(order_id, master_id) WHERE unassigned_at IS NULL` | FK order/`master`/`assigned_by → users RESTRICT`; «основной» мастер = первый активный |
| `diagnostics` | `order_id`, `author_id`, `description`, `findings`, `proposed_works`, `needed_parts`, `estimated_cost NUMERIC(12,2) NULL` | append-only (нет PUT/DELETE в MVP); индекс `(order_id, created_at DESC)`; `CHECK (estimated_cost IS NULL OR estimated_cost >= 0)` | FK order `RESTRICT`, author `RESTRICT` |
| `repair_works` | `order_id`, `title`, `description NULL`, `executor_id`, `performed_at`, `cost NUMERIC(12,2) NOT NULL DEFAULT 0`, `comment NULL` | `CHECK (cost >= 0)`; индекс `(order_id)` | FK order `RESTRICT`, executor `RESTRICT` |
| `cost_estimates` | `order_id`, `proposed_by`, `works_total NUMERIC(12,2)`, `parts_total NUMERIC(12,2)`, `total NUMERIC(12,2)`, `comment NULL`, `status` (`estimate_status`) DEFAULT `pending`, `decided_by NULL`, `decided_at NULL`, `decision_comment NULL` | `CHECK (total >= 0)`; частичный уникальный индекс `(order_id) WHERE status = 'pending'` — одно активное предложение; при `approved` сервис пишет `repair_orders.approved_total` | FK order `RESTRICT`; версии сохраняются (история не перезаписывается) |
| `parts` | `name`, `sku UNIQUE`, `category`, `unit`, `quantity_on_hand INT NOT NULL DEFAULT 0`, `min_quantity INT NULL`, `purchase_price NUMERIC(12,2) NOT NULL DEFAULT 0`, `sale_price NUMERIC(12,2) NOT NULL DEFAULT 0`, `is_active bool DEFAULT true`, `notes NULL` | `CHECK (quantity_on_hand >= 0)`, `CHECK (purchase_price >= 0)`, `CHECK (sale_price >= 0)`; индексы `(sku)`, `(is_active)` | 1—N `stock_movements`, `order_parts`; удаление — деактивация |
| `stock_movements` | `part_id`, `type` (`stock_movement_type`: receipt/write_off/adjustment), `quantity_delta INT` (≠ 0), `unit_purchase_price NUMERIC(12,2) NULL`, `unit_sale_price NUMERIC(12,2) NULL`, `order_id NULL`, `order_part_id NULL`, `user_id`, `comment NULL` | `CHECK (quantity_delta <> 0)`; **`UNIQUE (order_part_id)`** — одно движение на подтверждённое списание; индекс `(part_id, created_at DESC)` | FK `part_id → parts RESTRICT`, order/order_part `RESTRICT`, user `RESTRICT`; append-only |
| `order_parts` | `order_id`, `part_id`, `quantity INT` (> 0), `unit_sale_price NUMERIC(12,2)`, `unit_purchase_price NUMERIC(12,2)`, `status` (`order_part_status`) DEFAULT `pending`, `requested_by`, `decided_by NULL`, `decided_at NULL`, `decision_comment NULL` | `CHECK (quantity > 0)`; частичный уникальный индекс `(order_id, part_id) WHERE status IN ('pending','approved')`; цены — снапшот на момент запроса | FK order `RESTRICT`, part `RESTRICT`; статус `pending/approved/rejected/cancelled` |
| `payments` | `order_id`, `amount NUMERIC(12,2)`, `method` (`payment_method`: cash/card/transfer), `paid_at`, `created_by`, `comment NULL` | `CHECK (amount > 0)`; индекс `(order_id, paid_at)` | FK order/created_by `RESTRICT`; не редактируется и не удаляется |
| `refunds` | `payment_id`, `order_id`, `amount NUMERIC(12,2)`, `reason TEXT NOT NULL`, `created_by` | `CHECK (amount > 0)`; индексы `(order_id, created_at DESC)`, `(payment_id)` | FK `payment_id → payments RESTRICT`, order/user `RESTRICT`; append-only |
| `attachments` | `order_id`, `original_name`, `stored_name UNIQUE`, `content_type`, `size_bytes`, `sha256`, `uploaded_by` | `CHECK (size_bytes > 0)` | FK `order_id → repair_orders ON DELETE CASCADE`; файл в volume `uploads` |
| `audit_logs` | `actor_id NULL`, `action`, `entity_type`, `entity_id NULL`, `summary`, `payload JSONB NULL` | append-only; индексы `(created_at DESC)`, `(entity_type, entity_id)`, `(actor_id)` | FK `actor_id → users RESTRICT` (NULL — система/вход без сессии) |
| `idempotency_keys` | `key`, `user_id`, `endpoint`, `request_hash`, `response_status`, `response_body JSONB` | **`UNIQUE (user_id, endpoint, key)`** | FK `user_id → users RESTRICT` |

## 4. Ограничения БД (что именно защищено)

| Ограничение | Зачем |
|---|---|
| `parts.quantity_on_hand >= 0` | отрицательный остаток невозможен даже при ошибке сервиса |
| `UNIQUE (stock_movements.order_part_id)` | второе движение по одному списанию физически не создаётся |
| `UNIQUE (user_id, endpoint, key)` в `idempotency_keys` | повтор запроса не создаёт вторую операцию |
| частичный уникальный `order_parts(order_id, part_id) WHERE status IN ('pending','approved')` | один активный запрос одной детали на заявку |
| частичный уникальный `order_assignments(order_id, master_id) WHERE unassigned_at IS NULL` | нет двойного активного назначения |
| частичный уникальный `cost_estimates(order_id) WHERE status = 'pending'` | одно активное предложение стоимости |
| `UNIQUE (repair_orders.number)` + последовательность | уникальный номер заявки без гонок |
| `CHECK (amount > 0)` в `payments`/`refunds` | нулевые и отрицательные суммы запрещены |

## 5. Инварианты (проверяются сервисами, дублируются БД)

1. `repair_orders.approved_total` берётся только из утверждённой оценки; после утверждения любое изменение работ/деталей требует новой оценки (старая остаётся в истории).
2. `paid_total = Σpayments − Σrefunds`; `0 ≤ paid_total ≤ approved_total`; платёж без утверждённой оценки запрещён (409 `estimate_required`); `Σrefunds(payment) ≤ payment.amount`; `Σrefunds(order) ≤ Σpayments(order)`.
3. `parts.quantity_on_hand = Σ stock_movements.quantity_delta` по позиции.
4. Один `order_part` в статусе `approved` → ровно одно `stock_movement` (и ни одного для `pending/rejected/cancelled`).
5. `repair_orders.device_id` принадлежит `repair_orders.client_id`.
6. Мастер видит только заявки с активным назначением (`order_assignments.unassigned_at IS NULL`).
7. Повторное открытие допустимо только `issued`/`cancelled → in_repair`, с причиной 5–500 символов, только `manager`/`director`; иначе 409 (статус) или 403 (роль).
8. Платёж, возврат и движение склада не редактируются и не удаляются; исправление — новая запись.

## 6. Расчётные величины (`app/core/money.py` и `modules/*/service.py`)

```
works_total    = SUM(repair_works.cost)
parts_total    = SUM(order_parts.quantity * order_parts.unit_sale_price)      WHERE status = 'approved'
current_total  = works_total + parts_total                                   # «предварительно»
approved_total = repair_orders.approved_total                                 # только из утверждённой оценки
payments_total = SUM(payments.amount)
refunds_total  = SUM(refunds.amount)
paid_total     = payments_total - refunds_total                               # ≥ 0
balance        = approved_total - paid_total                                  # NULL, если оценка не утверждена
purchase_cost  = SUM(order_parts.quantity * order_parts.unit_purchase_price)  WHERE status = 'approved'
margin         = COALESCE(approved_total, current_total) - purchase_cost      # manager, director
revenue(period)= SUM(payments.amount WHERE paid_at в периоде) - SUM(refunds.amount WHERE created_at в периоде)
```

Все вычисления — `Decimal`, округление `quantize(Decimal("0.01"), ROUND_HALF_UP)`; суммы в API отдаются строками/числами с двумя знаками без `float` в промежуточных расчётах.

## 7. Нумерация заявок

- PostgreSQL-последовательность `repair_order_number_seq` (миграция `0002_order_number_seq.py`), старт 1.
- `repair_orders.number = "SD-{год создания}-{seq:06d}"`, например `SD-2026-000123`; уникальность — ограничением БД, гонки исключены последовательностью (номер выдаётся в той же транзакции, что и создание заявки).
- Номер не меняется после создания и не переиспользуется.

## 8. Миграции Alembic

1. `0001_initial.py` — все перечисленные таблицы, enum-типы, индексы, `CHECK`, частичные уникальные индексы. Autogenerate не гарантирует частичные индексы и `CHECK` — миграция проверяется вручную (`\d` в psql).
2. `0002_order_number_seq.py` — последовательность номеров заявок.
3. Отдельных миграций под возвраты/сессии нет: `refunds` и `idempotency_keys` входят в `0001`.
4. Проверка: `alembic upgrade head`, затем `alembic downgrade base && alembic upgrade head` на чистой БД — без ошибок.

## 9. Демонстрационные данные

- Seed (`python -m app.modules.seed`) идемпотентен по естественным ключам: `users.username`, `clients.phone`, `parts.sku`; повторный запуск не создаёт дублей.
- Состав: руководитель, 2 менеджера, 3 мастера; клиенты с устройствами четырёх типов; заявки на разных стадиях (включая `issued` с оплатой и `cancelled`); диагностика, работы, складские позиции, поступления, подтверждённые списания, полные и частичные платежи, один возврат.
- Пароль демо-пользователей — `SEED_DEFAULT_PASSWORD` из `.env`; в README помечен как демонстрационный. Сид падает с понятным сообщением, если переменная не задана.
- Тестовые учётные записи не предназначены для публичного сервера (ТЗ §13).

## 10. Резервное копирование

`pg_dump` в файл, восстановление `pg_restore`/`psql`, фактическая проверка восстановления на тестовой базе и фото из volume `uploads` — `docs/BACKUP.md` и `scripts/backup.sh|restore.sh|verify_restore.sh` (Этап 13). Существование скрипта не считается выполнением требования (ТЗ §14).
