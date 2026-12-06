# ServiceDesk CRM — API

Контракты утверждены на Этапе 0 (план §8). Единый префикс `/api`; реализация не меняет контракт без обновления этого документа.

## 1. Общие правила

- **Формат:** JSON (`application/json`); документы — HTML (`text/html`), файлы — поток с исходным `Content-Type`.
- **Аутентификация:** cookie `sd_session` (HttpOnly). Без действующей сессии — 401 `unauthorized`.
- **CSRF:** все мутации требуют заголовок `X-Requested-With: XMLHttpRequest`, а при наличии тела — `Content-Type: application/json` (или multipart для фото); иначе 403 `csrf_rejected`.
- **Права:** проверяются на сервере. Недостаточная роль — 403 `forbidden`; чужой объект мастера — 404 `not_found` (существование не раскрывается).
- **Суммы:** строка с двумя знаками (`"12500.00"`), вычисляется на сервере; клиентские суммы и остатки не принимаются на веру.
- **Пагинация:** `?page=1&page_size=20` (по умолчанию 20, максимум 100) → `{items, total, page, page_size}`.
- **Сортировка:** `?sort=-created_at` (`-` — убывание); допускается только по разрешённым полям.
- **Идемпотентность:** заголовок `Idempotency-Key` (UUID) обязателен для `POST /orders/{id}/payments`, `POST /payments/{id}/refunds`, `POST /stock/receipts`. Ключ резервируется до операции и коммитится вместе с ней; повтор с тем же ключом и телом → сохранённый ответ (200), без новой операции; тот же ключ с другим телом → 409 `idempotency_conflict`; параллельный повтор во время выполнения → 409 `idempotency_in_progress`.
- **Ошибки:** `{"error": {"code": "...", "message": "по-русски", "details": [...]}}`. Коды: 400 `validation_failed`/`insufficient_stock`/`amount_exceeds_balance`/`cancel_reason_required`, 401 `unauthorized`/`invalid_credentials`, 403 `forbidden`/`csrf_rejected`, 404 `not_found`, 409 `invalid_transition`/`precondition_failed`/`estimate_required`/`estimate_stale`/`pending_parts`/`refund_required`/`payment_required_for_issue`/`duplicate_active_part`/`refund_exceeds_payment`/`idempotency_conflict`/`idempotency_in_progress`/`attachment_limit_reached`/`receipt_not_available`, 413 `file_too_large`, 415 `invalid_file_type`, 422 `schema_validation_failed`, 500 `internal_error`.
- **Время:** ISO 8601 UTC (`2026-12-02T10:15:00Z`); клиент показывает локально.

## 2. `auth`

| Метод и путь | Доступ | Запрос | Ответ |
|---|---|---|---|
| `POST /auth/login` | гость | `{username, password}` | 200 `{user:{id,full_name,username,email,role,specialization}}` + `Set-Cookie: sd_session`; 401 `invalid_credentials` |
| `POST /auth/logout` | все | — | 204; сессия отозвана, cookie просрочен |
| `GET /auth/me` | все | — | 200 `{id,full_name,username,email,role,specialization}`; 401 |
| `POST /auth/change-password` | все | `{current_password, new_password}` | 200 `{message}`; проверяет текущий пароль, отзывает все прочие сессии |

## 3. `users` (director)

| Метод и путь | Запрос | Ответ |
|---|---|---|
| `GET /users?role=&is_active=&search=&page=` | — | 200 `{items:[UserSummary],…}`; `UserSummary = {id,full_name,username,email,role,specialization,is_active}` |
| `POST /users` | `{full_name, username, email?, password, role, specialization?}` | 201 `UserSummary`; 409 `username_taken` |
| `PATCH /users/{id}` | `{full_name?, email?, specialization?, is_active?, role?}` | 200 `UserSummary`; смена роли отзывает сессии пользователя |
| `POST /users/{id}/deactivate` | — | 200 `UserSummary` (`is_active=false`), сессии отозваны |
| `POST /users/{id}/reset-password` | `{new_password}` | 200 `{message}`, сессии отозваны |

Менеджеру и мастеру доступен только `GET /users` с сокращёнными полями (`id, full_name, role`) для выбора мастера; прочие вызовы — 403.

## 4. `clients`

| Метод и путь | Доступ | Запрос | Ответ |
|---|---|---|---|
| `GET /clients?search=&page=` | director, manager | — | 200 `{items:[{id,full_name,phone,email,orders_count,created_at}],…}` |
| `GET /clients/check-duplicate?phone=` | director, manager | — | 200 `{duplicate: bool, clients: [{id,full_name,phone}]}` (предупреждение, не запрет) |
| `POST /clients` | director, manager | `{full_name, phone, email?, note?}` | 201 `Client`; дубликат телефона не блокирует создание |
| `GET /clients/{id}` | director, manager; master — только клиент своей заявки | — | 200 `{…Client, devices:[DeviceSummary], orders:[OrderSummary]}`; мастеру возвращаются только устройства и заявки по его активным назначениям |
| `PATCH /clients/{id}` | director, manager | `{full_name?, phone?, email?, note?}` | 200 `Client` |
| `GET /clients/{id}/devices` | director, manager | — | 200 `{items:[DeviceSummary]}` |

## 5. `devices`

| Метод и путь | Доступ | Запрос | Ответ |
|---|---|---|---|
| `GET /devices?client_id=&type=&search=&page=` | director, manager | — | 200 `{items:[DeviceSummary],…}`; `DeviceSummary = {id,client_id,client_name,type,brand,model,serial_number}` (в списке `client_name` заполнено) |
| `POST /devices` | director, manager | `{client_id, type, brand, model, serial_number?, notes?}` | 201 `Device`; `type` ∈ `smartphone/laptop/tablet/desktop` |
| `GET /devices/{id}` | director, manager; master — устройство своей заявки | — | 200 `{…Device, client: ClientSummary, orders:[OrderSummary]}`; мастеру — только заявки по его активным назначениям |
| `PATCH /devices/{id}` | director, manager | `{type?, brand?, model?, serial_number?, notes?}` | 200 `Device` |

## 6. `orders`

| Метод и путь | Доступ | Запрос | Ответ |
|---|---|---|---|
| `GET /orders?q=&status=&date_from=&date_to=&master_id=&page=&sort=` | director, manager — все; master — только назначенные | — | 200 `{items:[OrderSummary],…}` |
| `POST /orders` | director, manager | `{client_id \| new_client, device_id \| new_device, reported_problem, intake_condition?, accessories?, master_ids?}` | 201 `Order`; 400 `device_foreign_client`; создаёт номер `SD-{YYYY}-{seq:06d}`, историю `∅ → new`, назначения и аудит в одной транзакции |
| `GET /orders/{id}` | все по правам | — | 200 `Order` (см. ниже) |
| `PATCH /orders/{id}` | director, manager | `{reported_problem?, intake_condition?, accessories?}` | 200 `Order` |
| `POST /orders/{id}/assignments` | director, manager | `{master_ids: [int]}` | 200 `{assignments:[…]}`; повтор не создаёт дубль; снятые сохраняются |
| `DELETE /orders/{id}/assignments/{assignment_id}` | director, manager | — | 200; проставляет `unassigned_at`, снятие в истории |
| `POST /orders/{id}/status` | director, manager; master — только переходы из `ROLES.md` §4 | `{status, comment?}` | 200 `Order`; 409 `invalid_transition`/`payment_required_for_issue`; 400 `cancel_reason_required`; повтор того же перехода → 200 без новой записи |
| `POST /orders/{id}/reopen` | director, manager | `{reason}` (5–500 символов) | 200 `Order` (`in_repair`, `issued_at=null`); 409 `invalid_transition` вне `issued`/`cancelled`; 403 мастеру |
| `GET /orders/{id}/history` | все по правам | — | 200 `{items:[{from_status,to_status,changed_by:{id,full_name},comment,created_at}]}` |

`OrderSummary = {id, number, created_at, client:{id,full_name}, device:{id,type,brand,model}, reported_problem, status, masters:[{id,full_name,is_primary}], approved_total|null, paid_total|null}` (финансовые поля только manager/director).

`Order` = шапка (`id, number, created_at, status, client, device, reported_problem, intake_condition, accessories, accepted_at, completed_at, issued_at, cancel_reason`) + `masters` + `finance` (по правам) + `parts` + `works` + `diagnostics_count` + `attachments` (метаданные). Закупочные цены и маржа мастеру не отдаются.

## 7. `orders/diagnostics`, `orders/works`

| Метод и путь | Доступ | Запрос |
|---|---|---|
| `GET/POST /orders/{id}/diagnostics` | добавление: director, master (свои назначенные, до `ready`); чтение: manager и участники | `{description, findings, proposed_works, needed_parts, estimated_cost?}` |
| `GET/POST /orders/{id}/works` | добавление: director, manager, master (свои назначенные, до `ready`) | `{title, description?, executor_id, performed_at, cost, comment?}`; `cost >= 0` |
| `PATCH /works/{id}` | director, manager; master — свою запись до `ready` | те же поля, кроме `order_id` |

Диагностика append-only: `PUT`/`DELETE` отсутствуют (история не перезаписывается бесследно).

## 8. `estimates`

| Метод и путь | Доступ | Запрос | Ответ |
|---|---|---|---|
| `GET /orders/{id}/estimates` | все по правам (мастер — без закупочных цен) | — | 200 `{items:[{id,status,works_total,parts_total,total,comment,proposed_by,decided_by,decided_at,created_at}]}` — версии истории |
| `POST /orders/{id}/estimates` | director, manager, master (назначенные, до `ready`) | `{comment?}` | 201 `Estimate`; суммы вычисляет сервер как снапшот `Σработы + Σутверждённые детали`; 409 `estimate_pending_exists`; 409 `pending_parts`, пока есть необработанные запросы деталей; 400 `no_works_and_parts` |
| `POST /estimates/{id}/approve` | director, manager | `{comment?}` | 200 `Estimate`; пересчитывает работы и утверждённые детали и пишет `repair_orders.approved_total`; 409 `estimate_stale`, если состав изменился после предложения; 409 `refund_required`, если оплачено больше новой суммы; 409 если не `pending` |
| `POST /estimates/{id}/reject` | director, manager | `{comment}` | 200 `Estimate`; `approved_total` не меняется |

Статусы сметы: `pending`, `approved`, `rejected`, `superseded`. Любое изменение работ (добавление или новая стоимость) и подтверждение запроса детали помечают все открытые сметы (`pending` и `approved`) как `superseded` и сбрасывают `approved_total` — требуется новое предложение и утверждение. `approved_total` всегда равен `Σработы + Σутверждённые детали` на момент утверждения.

## 9. `inventory` и `inventory/order-parts`

| Метод и путь | Доступ | Запрос | Ответ |
|---|---|---|---|
| `GET /parts?search=&is_active=&page=` | director, manager (закупка), master (без закупки) | — | 200 `{items:[{id,name,sku,category,unit,quantity_on_hand,min_quantity,purchase_price?,sale_price,is_active}],…}` |
| `POST /parts` | director | `{name, sku, category, unit, purchase_price, sale_price, min_quantity?, notes?}` | 201 `Part`; 409 `sku_taken` |
| `PATCH /parts/{id}` | director | `{name?, category?, unit?, purchase_price?, sale_price?, min_quantity?, notes?}` | 200 `Part` (остаток меняется только движениями) |
| `POST /parts/{id}/deactivate` | director | — | 200 `Part` (`is_active=false`) |
| `POST /stock/receipts` | director | `{part_id, quantity, unit_purchase_price, unit_sale_price?, comment?}` + `Idempotency-Key` | 201 `{movement, part}`; остаток увеличивается, движение `receipt` |
| `GET /stock/movements?part_id=&order_id=&date_from=&date_to=&page=` | director, manager; master — по своим заявкам | — | 200 `{items:[{id,part_id,type,quantity_delta,unit_purchase_price?,unit_sale_price?,order_id,order_part_id,user:{id,full_name},comment,created_at}],…}` |
| `GET /orders/{id}/parts` | все по правам (мастер — без закупки) | — | 200 `{items:[{id,part:{id,name,sku},quantity,unit_sale_price,status,requested_by,decided_by,decided_at,decision_comment}]}` |
| `POST /orders/{id}/parts` | director, manager, master (назначенные) | `{part_id, quantity}` | 201 `OrderPart` (`pending`); цены — снапшот продажной и закупочной цены позиции; остаток **не** уменьшается и не резервируется; 409 `duplicate_active_part` |
| `POST /orders/{id}/parts/{opid}/approve` | director, manager | — | 200 `OrderPart` (`approved`); под `FOR UPDATE` проверяет остаток → 409 `insufficient_stock`; уменьшает `quantity_on_hand` и создаёт одно движение (тип `write_off`); повтор (уже `approved`) → 409 `invalid_transition`, второе движение не создаётся |
| `POST /orders/{id}/parts/{opid}/reject` | director, manager | `{reason?}` | 200 (`rejected`), остаток не меняется |
| `POST /orders/{id}/parts/{opid}/cancel` | director, manager; master — свой запрос (`pending`) | — | 200 (`cancelled`) |

## 10. `finance`

| Метод и путь | Доступ | Запрос | Ответ |
|---|---|---|---|
| `GET /orders/{id}/finance` | director, manager — полностью; master — 403 | — | 200 `{works_total, parts_total, current_total, approved_total|null, payments_total, refunds_total, paid_total, balance|null, purchase_cost?, margin?, payment_state}` |
| `GET /orders/{id}/payments` | director, manager | — | 200 `{items:[{id,amount,method,paid_at,created_by,comment,refunds:[{id,amount,reason,created_at,created_by}]}]}` |
| `POST /orders/{id}/payments` | director, manager | `{amount, method, paid_at?, comment?}` + `Idempotency-Key` | 201 `Payment`; 409 `estimate_required` без `approved_total`; 400 `amount_exceeds_balance` (переплата запрещена); 422 `amount > 0` |
| `GET /orders/{id}/refunds` | director, manager | — | 200 `{items:[{id,payment_id,amount,reason,created_by,created_at}]}` |
| `POST /payments/{payment_id}/refunds` | director, manager | `{amount, reason}` + `Idempotency-Key` | 201 `Refund`; 409 `refund_exceeds_payment` (с учётом прошлых возвратов по платежу); уменьшает `paid_total`, баланс и выручку |

## 11. `attachments`, `documents`

| Метод и путь | Доступ | Запрос | Ответ |
|---|---|---|---|
| `GET /orders/{id}/attachments` | все по правам | — | 200 `{items:[{id,original_name,content_type,size_bytes,uploaded_by,created_at}]}` |
| `POST /orders/{id}/attachments` | director, manager, master (назначенные) | multipart `file` | 201 метаданные; JPEG/PNG/WebP, ≤ 10 МБ, ≤ 10 на заявку; 413 `file_too_large`, 400 `invalid_file_type`, 409 `attachment_limit_reached` |
| `GET /attachments/{id}/file` | все по правам к заявке | — | 200 поток файла, `Content-Disposition: inline; filename*=UTF-8''…`; 404 для чужого |
| `DELETE /attachments/{id}` | director, manager | — | 204; файл удаляется с диска |
| `GET /orders/{id}/documents/receipt` | все по правам | — | 200 `text/html`; квитанция о приёме (после `accepted`); до приёма — 409 `receipt_not_available` |
| `GET /orders/{id}/documents/act` | все по правам | — | 200 `text/html`; акт выполненных работ (`ready`/`issued`); 409 `invalid_transition` до `ready` |

## 12. `analytics`, `audit`, `health`

| Метод и путь | Доступ | Ответ |
|---|---|---|
| `GET /analytics/summary?date_from&date_to` | director, manager; master — без `revenue` | 200 `{date_from,date_to,orders_by_status,created_count,completed_count,recent_orders,attention_orders,revenue?}` — только из БД |
| `GET /analytics/orders-by-status?date_from&date_to` | director, manager; master — свои заявки | 200 `{items:{new:n,accepted:n,…}}` |
| `GET /analytics/master-load?date_from&date_to` | director, manager; master — только свои активные заявки без денег | 200 `{items:[{master_id,name,active_orders,works_count,share}]}` |
| `GET /analytics/revenue?date_from&date_to` | director, manager | 200 `{date_from,date_to,payments_total,refunds_total,revenue}` |
| `GET /audit?entity_type=&entity_id=&actor_id=&date_from=&date_to&page=` | director | 200 `{items:[{id,actor,action,entity_type,entity_id,summary,created_at}]}` |
| `GET /health` | без сессии (только loopback) | 200 `{status:"ok", db:"ok"}`; 503 `{status:"degraded", db:"error"}` |

Период аналитики по умолчанию — 30 дней; `date_from`/`date_to` — включительно; значение `revenue` = платежи по `paid_at` минус возвраты по `created_at` в периоде. `master-load` без дат сохраняет совместимость с `period` (конец периода, последние 30 дней); при `date_from`/`date_to` используются они включительно, а `works_count` считается по `performed_at`.

## 13. Матрица кодов по типовым ошибкам

| Ситуация | Код |
|---|---|
| Нет сессии / истекла / отозвана | 401 `unauthorized` |
| Неверная пара логин/пароль | 401 `invalid_credentials` |
| Роль не позволяет | 403 `forbidden` |
| Чужая заявка/клиент/устройство мастера | 404 `not_found` |
| Недопустимый переход статуса, повтор approve | 409 `invalid_transition` |
| Выдача без полной оплаты | 409 `payment_required_for_issue` |
| Платёж без утверждённой оценки | 409 `estimate_required` |
| Остаток меньше запрошенного при подтверждении | 409 `insufficient_stock` |
| Сумма сверх остатка (переплата) | 400 `amount_exceeds_balance` |
| Возврат больше остатка платежа | 409 `refund_exceeds_payment` |
| Нет/неверный `Idempotency-Key` | 400 `validation_failed` |
| Повтор ключа с другим телом | 409 `idempotency_conflict` |
| Отмена без причины | 400 `cancel_reason_required` |
| Ошибка схемы Pydantic | 422 `schema_validation_failed` |
