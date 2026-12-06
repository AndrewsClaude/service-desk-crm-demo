import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, UTC
from decimal import Decimal

from sqlalchemy import func, select

from app.db.enums import (
    DeviceType,
    OrderPartStatus,
    OrderStatus,
    PaymentMethod,
    Role,
)
from app.db.models.audit_log import AuditLog
from app.db.models.client import Client
from app.db.models.device import Device
from app.db.models.order import RepairOrder
from app.db.models.order_part import OrderPart
from app.db.models.part import Part
from app.db.models.payment import Payment
from app.db.models.refund import Refund
from app.db.models.repair_work import RepairWork

TEST_PASSWORD = "Password123!"


def _login(client, username: str) -> None:
    response = client.post(
        "/api/auth/login", json={"username": username, "password": TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text


def _order(
    db,
    author_id: int,
    number: str = "SD-2026-600001",
    status: OrderStatus = OrderStatus.in_repair,
    approved_total: str | None = None,
) -> RepairOrder:
    client_row = Client(full_name="Клиент Финансы", phone="+79997770001")
    db.add(client_row)
    db.flush()
    device = Device(
        client_id=client_row.id,
        type=DeviceType.laptop,
        brand="Asus",
        model="VivoBook",
    )
    db.add(device)
    db.flush()
    order = RepairOrder(
        number=number,
        client_id=client_row.id,
        device_id=device.id,
        reported_problem="Не работает",
        created_by=author_id,
        status=status,
        approved_total=approved_total,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def _work(db, order_id: int, executor_id: int, cost: str) -> RepairWork:
    row = RepairWork(
        order_id=order_id,
        title="Работа",
        executor_id=executor_id,
        performed_at=datetime.now(UTC),
        cost=cost,
    )
    db.add(row)
    db.commit()
    return row


def _part(db, order_id: int, user_id: int, price: str, qty: int, status):
    part = Part(
        name="Плата",
        sku=f"FIN-{order_id}-{qty}-{status.value}",
        category="Платы",
        unit="шт",
        purchase_price="100.00",
        sale_price=price,
        quantity_on_hand=10,
    )
    db.add(part)
    db.flush()
    row = OrderPart(
        order_id=order_id,
        part_id=part.id,
        quantity=qty,
        unit_sale_price=price,
        unit_purchase_price="100.00",
        status=status,
        requested_by=user_id,
        decided_by=user_id,
        decided_at=datetime.now(UTC),
    )
    db.add(row)
    db.commit()
    return row


def _payment_row(
    db,
    order_id: int,
    user_id: int,
    amount: str,
    method: PaymentMethod = PaymentMethod.cash,
) -> Payment:
    row = Payment(
        order_id=order_id,
        amount=amount,
        method=method,
        paid_at=datetime.now(UTC),
        created_by=user_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _refund_row(
    db, payment: Payment, order_id: int, user_id: int, amount: str
) -> Refund:
    row = Refund(
        payment_id=payment.id,
        order_id=order_id,
        amount=amount,
        reason="Тестовый возврат",
        created_by=user_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _pay(
    client,
    order_id: int,
    amount: str,
    key: str = "payment-key-1",
    method: str = "cash",
):
    return client.post(
        f"/api/orders/{order_id}/payments",
        headers={"Idempotency-Key": key},
        json={"amount": amount, "method": method},
    )


def _refund(
    client,
    payment_id: int,
    amount: str,
    key: str = "refund-key-1",
    reason: str = "Клиент вернул часть",
):
    return client.post(
        f"/api/payments/{payment_id}/refunds",
        headers={"Idempotency-Key": key},
        json={"amount": amount, "reason": reason},
    )


def test_totals_sum_works_and_approved_parts(client, make_user, db):
    director = make_user(Role.director, "fin-totals")
    order = _order(db, director.id, "SD-2026-600002")
    _work(db, order.id, director.id, "1000.00")
    _part(db, order.id, director.id, "2000.00", 2, OrderPartStatus.approved)
    _part(db, order.id, director.id, "5000.00", 1, OrderPartStatus.pending)

    from app.modules.finance.totals import compute_totals

    totals = compute_totals(db, order)
    assert totals.works_total == Decimal("1000.00")
    assert totals.parts_total == Decimal("4000.00")
    assert totals.current_total == Decimal("5000.00")


def test_balance_null_without_approval(client, make_user, db):
    director = make_user(Role.director, "fin-no-approval")
    order = _order(db, director.id, "SD-2026-600003")
    _work(db, order.id, director.id, "1000.00")

    from app.modules.finance.totals import compute_totals

    totals = compute_totals(db, order)
    assert totals.balance is None


def test_money_uses_two_decimals(client, make_user, db):
    director = make_user(Role.director, "fin-decimals")
    order = _order(db, director.id, "SD-2026-600004")
    _work(db, order.id, director.id, "0.10")
    _work(db, order.id, director.id, "0.20")

    from app.modules.finance.totals import compute_totals

    totals = compute_totals(db, order)
    assert totals.current_total == Decimal("0.30")


def test_margin_uses_current_total_before_approval(client, login, make_user, db):
    director = make_user(Role.director, "fin-margin-current-director")
    manager = make_user(Role.manager, "fin-margin-current-manager")
    order = _order(db, director.id, "SD-2026-600030")
    _work(db, order.id, director.id, "1000.00")
    _part(db, order.id, director.id, "100.00", 2, OrderPartStatus.approved)
    login(manager.username)

    body = client.get(f"/api/orders/{order.id}/finance").json()

    assert body["approved_total"] is None
    assert body["balance"] is None
    assert body["current_total"] == "1200.00"
    assert body["purchase_cost"] == "200.00"
    assert body["margin"] == "1000.00"


def test_master_forbidden_finance_403(client, login, make_user, db):
    director = make_user(Role.director, "fin-master-director")
    master = make_user(Role.master, "fin-master")
    order = _order(db, director.id, "SD-2026-600005", approved_total="1000.00")
    login(master.username)

    response = client.get(f"/api/orders/{order.id}/finance")

    assert response.status_code == 403


def test_manager_sees_purchase_cost_and_margin(client, login, make_user, db):
    director = make_user(Role.director, "fin-cost-director")
    manager = make_user(Role.manager, "fin-cost-manager")
    order = _order(db, director.id, "SD-2026-600006", approved_total="5000.00")
    _part(db, order.id, director.id, "500.00", 4, OrderPartStatus.approved)
    login(manager.username)

    response = client.get(f"/api/orders/{order.id}/finance")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["purchase_cost"] == "400.00"
    assert body["margin"] == "4600.00"


def test_margin_uses_approved_total_over_current(client, login, make_user, db):
    director = make_user(Role.director, "fin-margin-director")
    manager = make_user(Role.manager, "fin-margin-manager")
    order = _order(db, director.id, "SD-2026-600007", approved_total="1000.00")
    _work(db, order.id, director.id, "500.00")
    _part(db, order.id, director.id, "100.00", 3, OrderPartStatus.approved)
    login(manager.username)

    body = client.get(f"/api/orders/{order.id}/finance").json()

    assert body["current_total"] == "800.00"
    assert body["approved_total"] == "1000.00"
    assert body["margin"] == "700.00"


def test_totals_subtract_refunds(client, login, make_user, db):
    director = make_user(Role.director, "fin-refund-director")
    manager = make_user(Role.manager, "fin-refund-manager")
    order = _order(db, director.id, "SD-2026-600008", approved_total="1000.00")
    payment = _payment_row(db, order.id, director.id, "1000.00")
    _refund_row(db, payment, order.id, director.id, "300.00")
    login(manager.username)

    body = client.get(f"/api/orders/{order.id}/finance").json()

    assert body["payments_total"] == "1000.00"
    assert body["refunds_total"] == "300.00"
    assert body["paid_total"] == "700.00"
    assert body["balance"] == "300.00"


def test_partial_payment_updates_balance(client, login, make_user, db):
    director = make_user(Role.director, "pay-partial")
    order = _order(db, director.id, "SD-2026-600009", approved_total="8500.00")
    login(director.username)

    response = _pay(client, order.id, "2000.00")

    assert response.status_code == 201, response.text
    body = client.get(f"/api/orders/{order.id}/finance").json()
    assert body["paid_total"] == "2000.00"
    assert body["balance"] == "6500.00"
    assert body["payment_state"] == "partial"


def test_full_payment_balance_zero(client, login, make_user, db):
    director = make_user(Role.director, "pay-full")
    order = _order(db, director.id, "SD-2026-600010", approved_total="8500.00")
    login(director.username)

    response = _pay(client, order.id, "8500.00")

    assert response.status_code == 201
    body = client.get(f"/api/orders/{order.id}/finance").json()
    assert body["balance"] == "0.00"
    assert body["payment_state"] == "paid"


def test_payment_above_balance_400(client, login, make_user, db):
    director = make_user(Role.director, "pay-extra")
    order = _order(db, director.id, "SD-2026-600011", approved_total="8500.00")
    login(director.username)

    response = _pay(client, order.id, "8600.00")

    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "amount_exceeds_balance"
    assert body["error"]["details"]["available"] == "8500.00"


def test_payment_without_approved_total_409(client, login, make_user, db):
    director = make_user(Role.director, "pay-no-estimate")
    order = _order(db, director.id, "SD-2026-600012")
    login(director.username)

    response = _pay(client, order.id, "100.00")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "estimate_required"


def test_negative_or_zero_amount_422(client, login, make_user, db):
    director = make_user(Role.director, "pay-invalid")
    order = _order(db, director.id, "SD-2026-600013", approved_total="1000.00")
    login(director.username)

    assert _pay(client, order.id, "0").status_code == 422
    assert _pay(client, order.id, "-10.00", key="k2").status_code == 422


def test_same_idempotency_key_returns_same_payment(client, login, make_user, db):
    director = make_user(Role.director, "pay-idem")
    order = _order(db, director.id, "SD-2026-600014", approved_total="5000.00")
    login(director.username)

    first = _pay(client, order.id, "2000.00", key="stable")
    second = _pay(client, order.id, "2000.00", key="stable")

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    payments = client.get(f"/api/orders/{order.id}/payments").json()["items"]
    assert len(payments) == 1


def test_concurrent_same_idempotency_key_creates_one_payment(
    client, login, make_user, db, make_client
):
    director = make_user(Role.director, "pay-idem-race")
    order = _order(db, director.id, "SD-2026-600031", approved_total="5000.00")
    login(director.username)
    barrier = threading.Barrier(2)
    results: list[int] = []

    def worker():
        with make_client() as thread_client:
            _login(thread_client, director.username)
            barrier.wait()
            results.append(
                _pay(thread_client, order.id, "2000.00", key="same-race").status_code
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker), pool.submit(worker)]
        for future in futures:
            future.result()

    assert results.count(201) == 1
    assert all(status in {200, 409} for status in results if status != 201)
    payments = client.get(f"/api/orders/{order.id}/payments").json()["items"]
    assert len(payments) == 1
    assert Decimal(payments[0]["amount"]) == Decimal("2000.00")


def test_two_payments_sequential_cap(client, login, make_user, db):
    director = make_user(Role.director, "pay-cap")
    order = _order(db, director.id, "SD-2026-600015", approved_total="5000.00")
    login(director.username)
    assert _pay(client, order.id, "3000.00", key="cap-1").status_code == 201
    assert _pay(client, order.id, "2000.00", key="cap-2").status_code == 201

    response = _pay(client, order.id, "0.01", key="cap-3")

    assert response.status_code == 400


def test_master_cannot_add_payment_403(client, login, make_user, db):
    director = make_user(Role.director, "pay-master-director")
    master = make_user(Role.master, "pay-master")
    order = _order(db, director.id, "SD-2026-600016", approved_total="1000.00")
    login(master.username)

    assert _pay(client, order.id, "100.00").status_code == 403


def test_payment_written_to_audit(client, login, make_user, db):
    director = make_user(Role.director, "pay-audit")
    order = _order(db, director.id, "SD-2026-600017", approved_total="1000.00")
    login(director.username)

    payment = _pay(client, order.id, "400.00").json()

    count = db.scalar(
        select(func.count(AuditLog.id)).where(
            AuditLog.action == "payment.created", AuditLog.entity_id == payment["id"]
        )
    )
    assert count == 1


def test_list_payments_with_refunds(client, login, make_user, db):
    director = make_user(Role.director, "pay-list")
    order = _order(db, director.id, "SD-2026-600018", approved_total="5000.00")
    login(director.username)
    payment = _pay(client, order.id, "1000.00").json()
    _refund(client, payment["id"], "200.00")

    response = client.get(f"/api/orders/{order.id}/payments")

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["amount"] == "1000.00"
    assert item["refunds"][0]["amount"] == "200.00"


def test_partial_refund_reduces_paid_and_balance(client, login, make_user, db):
    director = make_user(Role.director, "refund-partial")
    order = _order(db, director.id, "SD-2026-600019", approved_total="8500.00")
    login(director.username)
    payment = _pay(client, order.id, "8500.00").json()

    response = _refund(client, payment["id"], "2000.00")

    assert response.status_code == 201, response.text
    body = client.get(f"/api/orders/{order.id}/finance").json()
    assert body["paid_total"] == "6500.00"
    assert body["balance"] == "2000.00"


def test_full_refund_allowed_balance_full(client, login, make_user, db):
    director = make_user(Role.director, "refund-full")
    order = _order(db, director.id, "SD-2026-600020", approved_total="1000.00")
    login(director.username)
    payment = _pay(client, order.id, "1000.00").json()

    assert _refund(client, payment["id"], "1000.00").status_code == 201
    body = client.get(f"/api/orders/{order.id}/finance").json()
    assert body["paid_total"] == "0.00"
    assert body["balance"] == "1000.00"


def test_refund_exceeding_payment_400(client, login, make_user, db):
    director = make_user(Role.director, "refund-exceed")
    order = _order(db, director.id, "SD-2026-600021", approved_total="1000.00")
    login(director.username)
    payment = _pay(client, order.id, "1000.00").json()

    response = _refund(client, payment["id"], "1000.01")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "refund_exceeds_payment"
    body = client.get(f"/api/orders/{order.id}/finance").json()
    assert body["paid_total"] == "1000.00"


def test_refund_after_previous_refund_capped(client, login, make_user, db):
    director = make_user(Role.director, "refund-cap")
    order = _order(db, director.id, "SD-2026-600022", approved_total="1000.00")
    login(director.username)
    payment = _pay(client, order.id, "1000.00").json()
    assert _refund(client, payment["id"], "600.00", key="r1").status_code == 201

    response = _refund(client, payment["id"], "401.00", key="r2")

    assert response.status_code == 409


def test_refund_requires_reason(client, login, make_user, db):
    director = make_user(Role.director, "refund-reason")
    order = _order(db, director.id, "SD-2026-600023", approved_total="1000.00")
    login(director.username)
    payment = _pay(client, order.id, "1000.00").json()

    response = client.post(
        f"/api/payments/{payment['id']}/refunds",
        headers={"Idempotency-Key": "no-reason"},
        json={"amount": "100.00"},
    )

    assert response.status_code == 422


def test_refund_same_idempotency_key_creates_one_row(client, login, make_user, db):
    director = make_user(Role.director, "refund-idem")
    order = _order(db, director.id, "SD-2026-600024", approved_total="1000.00")
    login(director.username)
    payment = _pay(client, order.id, "1000.00").json()

    first = _refund(client, payment["id"], "100.00", key="same-refund")
    second = _refund(client, payment["id"], "100.00", key="same-refund")

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    rows = client.get(f"/api/orders/{order.id}/refunds").json()["items"]
    assert len(rows) == 1


def test_master_cannot_refund_403(client, login, make_user, db):
    director = make_user(Role.director, "refund-master-director")
    master = make_user(Role.master, "refund-master")
    order = _order(db, director.id, "SD-2026-600025", approved_total="1000.00")
    login(director.username)
    payment = _pay(client, order.id, "1000.00").json()
    login(master.username)

    assert _refund(client, payment["id"], "100.00").status_code == 403


def test_manager_can_refund(client, login, make_user, db):
    director = make_user(Role.director, "refund-manager-director")
    manager = make_user(Role.manager, "refund-manager")
    order = _order(db, director.id, "SD-2026-600026", approved_total="1000.00")
    login(director.username)
    payment = _pay(client, order.id, "1000.00").json()
    login(manager.username)

    assert _refund(client, payment["id"], "100.00").status_code == 201


def test_refund_reduces_revenue(client, login, make_user, db):
    director = make_user(Role.director, "refund-revenue")
    order = _order(db, director.id, "SD-2026-600027", approved_total="1000.00")
    login(director.username)
    payment = _pay(client, order.id, "1000.00").json()
    _refund(client, payment["id"], "250.00")

    finance = client.get(f"/api/orders/{order.id}/finance").json()
    assert finance["payments_total"] == "1000.00"
    assert finance["refunds_total"] == "250.00"
    assert finance["paid_total"] == "750.00"


def test_concurrent_refunds_do_not_exceed_payment(
    client, login, make_user, db, make_client
):
    director = make_user(Role.director, "refund-race-director")
    manager = make_user(Role.manager, "refund-race-manager")
    order = _order(db, director.id, "SD-2026-600028", approved_total="1000.00")
    login(director.username)
    payment = _pay(client, order.id, "1000.00").json()

    barrier = threading.Barrier(5)
    results = []

    def worker(index: int):
        with make_client() as thread_client:
            _login(thread_client, manager.username)
            barrier.wait()
            response = _refund(
                thread_client, payment["id"], "300.00", key=f"race-{index}"
            )
            results.append(response.status_code)

    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = [pool.submit(worker, index) for index in range(5)]
        for future in futures:
            future.result()

    assert results.count(201) == 3
    assert results.count(409) == 2
    rows = client.get(f"/api/orders/{order.id}/refunds").json()["items"]
    assert len(rows) == 3
    assert sum(Decimal(row["amount"]) for row in rows) == Decimal("900.00")


def test_cancelled_allowed_after_full_refund(client, login, make_user, db):
    director = make_user(Role.director, "refund-cancel")
    order = _order(db, director.id, "SD-2026-600029", approved_total="1000.00")
    login(director.username)
    payment = _pay(client, order.id, "1000.00").json()
    assert _refund(client, payment["id"], "1000.00").status_code == 201

    response = client.post(
        f"/api/orders/{order.id}/status",
        json={"status": "cancelled", "comment": "После возврата"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "cancelled"
