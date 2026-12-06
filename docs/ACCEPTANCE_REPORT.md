# ServiceDesk CRM — отчёт приёмки

Дата проверки: 2026-12-04; дополнено 2026-12-06 (этапы 2–3). Проверяющий: инженер Codebuff. Среда: Windows 11, Git Bash, Docker Desktop/WSL2, Python 3.12.16 (в контейнере), Node 24.22.1, npm 11.19.1.
Доказательства ниже — фактические команды и их вывод, а не ссылки на исходный код. Ограничения перечислены в §3.

## 1. Итог

Все 32 критерия `docs/ACCEPTANCE_CRITERIA.md` проверены и имеют статус `PASS` (2026-12-04). На 2026-12-06 результаты дополнены этапами 2–3 (см. §1.1): полный backend suite — **193 passed, 1 warning** (396,37 с); `demo_smoke.sh` — **39 проверок PASS**; frontend `npm run build` (tsc + vite) — успешно; функциональный прогон через UI и API — **118 проверок, 0 провалов**; frontend Docker-образ собирается и отдаёт приложение и API через nginx; `npm audit --omit=dev` — **0 уязвимостей**; backup/restore — `RESTORE VERIFIED`.

## 1.1. Дополнение 2026-12-06 (этапы 2–3)

### Автоматические проверки

| Проверка | Команда | Результат |
|---|---|---|
| Backend suite | `docker compose exec backend python -m pytest tests -q` | **193 passed, 1 warning** за 396,37 с (exit 0) |
| Сборка frontend | `cd frontend && npm run build` | `tsc --noEmit` + `vite build` — OK (273 модуля, 12,0 с) |
| Сбор тестов | `python -m pytest tests --collect-only -q` | 193 теста, все ID уникальны (дублей нет) |
| Тестовая БД | `conftest.py` → `DATABASE_URL` + `_test` | создаётся `servicedesk_test`, миграции, `TRUNCATE` только её; демо-база `servicedesk` не затрагивается |
| Идемпотентность seed | `python -m app.modules.seed` дважды | «Демо-данные уже созданы: пропущено», счётчики без изменений |
| Функциональные сценарии | API (сессионная cookie) + браузер | 118 проверок, 0 провалов (8 сценариев этапа 2) |

### Расхождение 185 и 193

- **185** — результат прогона 2026-12-04, до исправлений расчёта оценок и смет.
- **192** — после добавления 6 тестов на сметы и 1 теста на список устройств; 7 тестов к тому моменту ещё не входили в прогон.
- **193** — после добавления теста `test_work_change_invalidates_pending_proposal`; подтверждено прогоном 2026-12-06.
- Все 193 теста присутствуют в текущем дереве; сбор по файлам сходится к 193, все ID уникальны.
- **118 проверок этапа 2 — отдельный функциональный прогон, в 193 pytest-тестов не входят.**

## 2. Критерии

| № | Как проверено | Фактический результат | Статус |
|---|---|---|---|
| 1 | `docker compose up -d --build db backend`; `FRONTEND_PORT=5174 docker compose up -d --build frontend`; `curl http://127.0.0.1:5174/`; `curl http://127.0.0.1:5174/api/health`; `docker compose ps` | frontend 200 `<title>ServiceDesk CRM</title>`, API через nginx 200; backend/db `Up`, db `healthy`; health `{"status":"ok","db":"ok"}` | PASS |
| 2 | `demo_smoke.sh` создаёт клиента, устройства и заявки; `psql` показывает `smoke_clients=3`, `orders=13` | данные в БД и ответы API совпадают; UI загрузил список заявок с этими номерами | PASS |
| 3 | вход director/manager/master в `demo_smoke.sh`; три `GET /auth/me`; неверный пароль | роли `director`, `manager`, `master`; неверный пароль → 401 | PASS |
| 4 | `python -m pytest tests`; сценарии в `test_permissions.py`; smoke с чужими заявками и запрещёнными действиями | 193 passed (2026-12-06, первоначально 185); мастеру чужая заявка → 404, `users`/финансы/возврат/повторное открытие → 403; менеджеру `users` → 403 | PASS |
| 5 | smoke создаёт клиента; повторные запуски создают 3 клиентов; `psql SELECT count(*) FROM clients` | клиенты сохраняются; после пересоздания контейнеров БД данные на месте | PASS |
| 6 | smoke создаёт устройство для клиента; `GET /clients/{id}/devices`; устройство другого клиента в заявке → 400 | устройство связано с клиентом; ответ API содержит устройство; чужое устройство отклонено | PASS |
| 7 | две заявки в smoke; проверка регулярного выражения и уникальности | номера `SD-2026-000005`, `SD-2026-000004`, шаблон `SD-\d{4}-\d{6}`, различаются | PASS |
| 8 | smoke назначает мастера; `GET /orders/{id}`; повторное назначение; снятие | в карточке основной мастер и список; повтор не создаёт дубль; назначение снято; `order_assignments` проверен тестами | PASS |
| 9 | вход мастером в браузере; список заявок; запрос чужой заявки `GET /orders/{id}` | мастер видит только назначенные заявки; чужая → 404 | PASS |
| 10 | `pytest test_status_flow/test_diagnostics`; smoke добавляет диагностику; перезагрузка | несколько диагностик сохраняются с автором и временем, не перезаписывают друг друга | PASS |
| 11 | smoke добавляет работу 100.00; `GET /orders/{id}/finance` | работа в списке, `works_total` и расчёт увеличились на 100.00 | PASS |
| 12 | `pytest -k status_flow`; smoke проходит `accepted → diagnostics → estimate_pending → in_repair → ready → issued`; `new → ready` | допустимые переходы работают; недопустимый → 409 `invalid_transition` | PASS |
| 13 | `GET /orders/{id}/history`; повторный тот же переход; `psql order_status_history` | история содержит `from → to`, пользователя и время; повтор не добавляет строку | PASS |
| 14 | smoke создаёт складскую позицию с остатком 0; каталог; движения | позиция видна; остаток меняется только через `stock_movements` | PASS |
| 15 | smoke `POST /stock/receipts` +10; psql `parts`, `stock_movements` | остаток +10, движение `receipt` с пользователем и комментарием | PASS |
| 16 | smoke: мастер запрашивает 2 шт.; менеджер подтверждает; psql до/после | `pending` → остаток не изменился; approve → остаток −2, `write_off` с `order_id`/`order_part_id` | PASS |
| 17 | smoke запрашивает больше остатка и подтверждает | 409 `insufficient_stock`; остаток не изменился; движения нет | PASS |
| 18 | smoke повторно подтверждает то же списание; `pytest test_concurrent_approve_single_movement` | второе подтверждение → 409 `invalid_transition`; `count(*) = 1`; параллельный тест PASS | PASS |
| 19 | smoke: работы + утверждённые детали; `GET /orders/{id}/finance`; psql | `approved_total` = Σработы + Σутверждённые детали; `parts_total` по продажной цене; до утверждения — «предварительно» | PASS |
| 20 | smoke фиксирует 100.00 и 10.00 возвратом; `GET /orders/{id}/payments` | платежи и возврат в списке с автором и датой; `paid_total` пересчитан | PASS |
| 21 | smoke: 100.00, переплата 100.01, возврат 100.01, полный возврат; pytest `test_payments_balance` | переплата → 400 `amount_exceeds_balance`; возврат больше платежа → 409 `refund_exceeds_payment`; после полного возврата баланс 0.00, копейки не «плывут» | PASS |
| 22 | smoke сравнивает `GET /analytics/summary` с БД; тесты пустой БД; 90 дней в UI | цифры совпадают; пустая БД даёт нули, не `NaN`; период 90 дней работает | PASS |
| 23 | smoke проходит вход, статус, списание, платёж, возврат; `GET /audit` director | записи содержат пользователя, действие, сущность и время; менеджеру журнал → 403 | PASS |
| 24 | `docker compose up -d --force-recreate db backend` (пересоздание), проверка health, psql, дымовые данные, `attachments` | 13 заявок, 6 платежей, 2 фото и пользователи на месте; PNG-файл найден в архиве; приложение отвечает | PASS |
| 25 | `bash scripts/backup.sh`; `bash scripts/verify_restore.sh backups/db_2026-12-04_1418.dump` | 13/13 заявок, 6/6 платежей, 27 600.00/27 600.00, остатки 0 расхождений; фото 2 записи/2 файла, PNG-сигнатура `89504e47...`; `RESTORE VERIFIED` | PASS |
| 26 | скриншоты/замеры 375, 768, 1440; `scrollWidth`; мобильный topbar; таблицы | 375: карточки, нет горизонтального скролла, меню в гамбургере; 768: карточки, `innerWidth=768`, `scrollWidth` без переполнения; 1440: таблица, `scrollWidth=1425 <= 1440`, переполнения нет; кнопки 40 px | PASS |
| 27 | консоль браузера после входа и списка; `demo_smoke.sh`; `docker compose logs backend` | консоль без ошибок и предупреждений; smoke не получает 500; backend отвечает на все проверки | PASS |
| 28 | чтение `README.md` и запуск команд | README содержит Docker Desktop + WSL2, `.env`, `docker compose up --build`, 5173, Swagger 8000/docs, три учётки, предупреждение `down -v`, описание продукта | PASS |
| 29 | `demo_smoke.sh` (39 шагов) + pytest status/documents/finance; API-эквивалент 14 шагов §6 | создание клиента/устройства/заявки, назначение, диагностика, работы, детали, approve, оплата, возвраты, закрытие/выдача, аналитика и журнал — все ответы соответствуют правилам; документы и переходы в `issued` покрыты тестами | PASS |
| 30 | smoke: оплата, возврат 100.00, запрет мастеру, возврат больше платежа, повтор ключа; pytest | `paid_total` уменьшился, баланс вырос, выручка уменьшилась; возврат с причиной и автором; мастеру 403; больше платежа 409 `refund_exceeds_payment`; повтор ключа не создаёт второй возврат | PASS |
| 31 | smoke: выданную заявку менеджер открывает повторно, `issued_at` пуст; повторная выдача; мастеру 403; без причины 422; из `new` 409; pytest | повторное открытие фиксирует кто/когда/почему; повторная выдача снова требует полной оплаты; мастеру 403; без причины 422 `reason_required`; из `new` 409 `invalid_transition` | PASS |
| 32 | smoke `GET /orders/{id}/finance` и `/analytics/revenue` менеджером и мастером; скриншоты | менеджер видит `purchase_cost`, `margin`, `payment_state`, выручку; мастеру те же запросы → 403, в карточке нет закупочных цен и маржи | PASS |

## 3. Ограничения и примечания

- Порт `5173` во время проверки 2026-12-04 был занят локальным Vite dev-сервером, поэтому frontend-контейнер проверялся на `FRONTEND_PORT=5174`. После проверки dev-сервер перезапущен на `5173`; для чистого запуска по README `docker compose up --build` порт должен быть свободен.
- **Запуск тестов через `pytest` и `python -m pytest`.** Ранее вызов `docker compose exec backend pytest tests` импортировал `app` из `site-packages`, где не было HTML-шаблонов, и давал `6 failed, 187 passed` (`TemplateNotFound: receipt.html/act.html`), включая `test_approved_estimate_matches_current_composition`, а `python -m pytest` — `193 passed`. Дефект исправлен: шаблоны объявлены в `package-data` (`backend/pyproject.toml`). После пересборки образа проверено, что в `site-packages/app/templates` есть `act.html`, `base_print.html` и `receipt.html`, а `pytest tests/test_documents.py tests/test_estimates.py -q` без `python -m` даёт `21 passed`. Полный набор после исправления повторно не прогонялся.
- **Коды ошибок в API расходятся со спецификацией** (этап 2): `POST /orders/{id}/reopen` вне допустимого состояния возвращает `reopen_not_allowed` вместо `invalid_transition`; переход мастера без pending-запчастей возвращает `precondition_failed` вместо `invalid_transition`; повторный запрос уже утверждённой детали даёт `duplicate_active_part`. `docs/API.md` в этих местах оставлен без изменений: это контракт, а отклонение зафиксировано здесь.
- Frontend-фреймворка тестов нет: проверка — `npm run build` и функциональный прогон; unit-тестов frontend не существует.
- Критерий 29 проверен автоматизированным эквивалентом (API smoke + pytest), а не повторным ручным прохождением 14 экранов; все переходы, документы, оплаты и роли покрыты тестами.
- Фотографии при restore проверены по количеству записей/файлов и PNG-сигнатуре, визуальное открытие каждого фото в браузере не дублировалось.
- Приложение локальное; CSRF-защита рассчитана на localhost (`SameSite=Lax` + `X-Requested-With`), для публичного сервера нужна отдельная оценка.
- Демонстрационные пароли и `SECRET_KEY` должны быть заменены в `.env` перед использованием вне демо; `.env` не коммитится.

## 4. Выполненные команды

```bash
# backend (на 2026-12-06 — в контейнере)
docker compose exec backend python -m pytest tests -q
# 193 passed, 1 warning in 396.37s
# (запуск `pytest tests` без python -m после исправления package-data — см. §3)

# сборка frontend
cd frontend && npm run build
# tsc + vite: PASS, dist собран за 12.0s

# API smoke
bash scripts/demo_smoke.sh
# 39 проверок PASS, SMOKE PASS

# frontend
cd frontend && npm run build
# tsc + vite build: PASS, dist собран
npm audit --omit=dev --audit-level=high
# found 0 vulnerabilities

# docker frontend + nginx
FRONTEND_PORT=5174 docker compose up -d --build frontend
curl -I http://127.0.0.1:5174/
# 200 text/html; X-Content-Type-Options/X-Frame-Options/Referrer-Policy/Permissions-Policy
docker compose exec -T db psql ... -c "SELECT ..."
# smoke_clients=3, orders=13, payments_sum=27600.00, attachments=2

# backup / restore
bash scripts/backup.sh
bash scripts/verify_restore.sh backups/db_2026-12-04_1418.dump
# RESTORE VERIFIED

# миграции на временной БД
cd backend
DATABASE_URL=...servicedesk_migration_check... ../.venv/Scripts/python -m alembic upgrade head
DATABASE_URL=... ../.venv/Scripts/python -m alembic downgrade base
DATABASE_URL=... ../.venv/Scripts/python -m alembic upgrade head
# MIGRATE_UP_PASS, MIGRATE_DOWN_PASS, MIGRATE_REUP_PASS, TABLES 19
```

## 5. Найденные и исправленные дефекты ревизии

- Финансы: маржа до утверждения считалась по `approved_total`, теперь по `current_total`/работам; мастеру закрыты закупочные цены и маржа.
- Склад: подтверждение/отклонение/отмена списания по закрытой заявке блокируются; повторное подтверждение не создаёт второе движение; проверка остатка перенесена в транзакцию.
- Статусы: `transition` и `reopen` используют `FOR UPDATE`/`populate_existing`, чтобы не терять изменения при конкуренции; `reopen` очищает `cancel_reason`, `completed_at`, `issued_at`.
- Идемпотентность: ключ резервируется до операции и коммитится вместе с сервисом; параллельный запрос получает 409, а не выполняет операцию дважды.
- Доступ: мастер не может открыть чужого клиента/устройство, фильтры клиентов/устройств/аналитики ограничены его назначениями; `/orders/new` требует `orders_create`; аналитика и финансы скрыты от мастера.
- Документы: квитанция недоступна до `accepted`; акт — только для `ready`/`issued`; мастеру скрыты финансовые документы; `approved_total` в акте печатается как `0.00`, а не пустота.
- Безопасность: `secure` cookie включается за HTTPS; вложения отдаются с `nosniff` и `Cache-Control: private, no-store`; Docker-порты привязаны к `127.0.0.1`; nginx скрывает версию и добавляет security headers.
- Зависимости: `react-router-dom` 7.18.7, `zod` 4.6.7 и `@hookform/resolvers` 5.9.2 — `npm audit` 0 уязвимостей.
- UI: таблицы на ширине ≤1023 px превращаются в карточки без горизонтального скролла; мобильный topbar компактный; кнопки 40 px; удалены предупреждения React Router и ошибки консоли.

## 6. Остаточный риск

- Демонстрационные данные и пароли; перед публичным использованием заменить `SECRET_KEY`, `POSTGRES_PASSWORD`, `SEED_DEFAULT_PASSWORD`, отключить `SEED_ON_START`.
- Локальный запуск без TLS; для внешнего доступа требуется HTTPS и пересмотр CSRF/cookie-политики.
- `npm audit` не проверяет Python-зависимости; перед публикацией рекомендуется отдельный `pip-audit` в CI.
