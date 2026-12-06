import pytest
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from app.db.enums import OrderStatus, PaymentMethod, Role
from app.db.models.client import Client
from app.db.models.device import Device
from app.db.models.order import RepairOrder
from app.db.models.order_assignment import OrderAssignment
from app.db.models.payment import Payment
from app.db.models.refund import Refund
from app.db.models.repair_work import RepairWork

PASSWORD = "Password123!"


def _login(client, username):
    response = client.post(
        "/api/auth/login", json={"username": username, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text


def _order(db, user_id, number, status=OrderStatus.new, created_at=None, issued_at=None):
    client_row = Client(full_name=f"Клиент {number}", phone=f"+7999{number[-6:]}")
    db.add(client_row)
    db.flush()
    device = Device(
        client_id=client_row.id,
        type="laptop",
        brand="Lenovo",
        model="IdeaPad",
    )
    db.add(device)
    db.flush()
    order = RepairOrder(
        number=number,
        client_id=client_row.id,
        device_id=device.id,
        reported_problem="Тест аналитики",
        created_by=user_id,
        status=status,
        created_at=created_at or datetime.now(UTC),
        issued_at=issued_at,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def _assign(db, order, master_id, assigned_by):
    db.add(
        OrderAssignment(
            order_id=order.id, master_id=master_id, assigned_by=assigned_by
        )
    )
    db.commit()


def _payment(db, order, user_id, amount, paid_at=None):
    row = Payment(
        order_id=order.id,
        amount=amount,
        method=PaymentMethod.cash,
        paid_at=paid_at or datetime.now(UTC),
        created_by=user_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _refund(db, payment, order, user_id, amount, created_at=None):
    row = Refund(
        payment_id=payment.id,
        order_id=order.id,
        amount=amount,
        reason="Частичный возврат",
        created_by=user_id,
    )
    db.add(row)
    if created_at is not None:
        row.created_at = created_at
    db.commit()
    return row


def _work(db, order, master_id, cost, performed_at=None):
    row = RepairWork(
        order_id=order.id,
        title="Работа",
        executor_id=master_id,
        performed_at=performed_at or datetime.now(UTC),
        cost=cost,
    )
    db.add(row)
    db.commit()
    return row


def test_summary_counts_by_status_from_db(client, make_user, db, login):
    director = make_user(Role.director, "an-summary")
    _order(db, director.id, "SD-2026-700001", OrderStatus.new)
    _order(db, director.id, "SD-2026-700002", OrderStatus.in_repair)
    _order(db, director.id, "SD-2026-700003", OrderStatus.issued)
    login(director.username)

    response = client.get("/api/analytics/summary")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["orders_by_status"]["new"] == 1
    assert body["orders_by_status"]["in_repair"] == 1
    assert body["orders_by_status"]["issued"] == 1
    assert body["orders_by_status"]["ready"] == 0
    assert body["created_count"] == 3


def test_revenue_sums_payments_in_period(client, make_user, db, login):
    director = make_user(Role.director, "an-revenue")
    order = _order(db, director.id, "SD-2026-700004")
    _payment(db, order, director.id, "1000.00")
    _payment(db, order, director.id, "500.50", paid_at=datetime.now(UTC) - timedelta(days=40))
    login(director.username)

    response = client.get("/api/analytics/revenue")

    assert response.status_code == 200, response.text
    assert Decimal(response.json()["revenue"]) == Decimal("1000.00")


def test_revenue_excludes_payments_outside_period(client, make_user, db, login):
    director = make_user(Role.director, "an-revenue-outside")
    order = _order(db, director.id, "SD-2026-700005")
    _payment(
        db,
        order,
        director.id,
        "999.00",
        paid_at=datetime.now(UTC) - timedelta(days=50),
    )
    login(director.username)

    response = client.get("/api/analytics/revenue")

    assert response.status_code == 200
    assert Decimal(response.json()["revenue"]) == Decimal("0.00")


def test_revenue_net_of_refunds(client, make_user, db, login):
    director = make_user(Role.director, "an-revenue-refunds")
    order = _order(db, director.id, "SD-2026-700006")
    payment = _payment(db, order, director.id, "5000.00")
    _refund(db, payment, order, director.id, "1500.00")
    login(director.username)

    response = client.get("/api/analytics/revenue")

    assert response.status_code == 200
    assert Decimal(response.json()["revenue"]) == Decimal("3500.00")


def test_manager_sees_revenue(client, make_user, login):
    manager = make_user(Role.manager, "an-manager")
    login(manager.username)

    response = client.get("/api/analytics/summary")

    assert response.status_code == 200
    assert response.json()["revenue"] == "0.00"


def test_master_has_no_revenue(client, make_user, login):
    master = make_user(Role.master, "an-master-no-money")
    login(master.username)

    summary = client.get("/api/analytics/summary")
    revenue = client.get("/api/analytics/revenue")

    assert summary.status_code == 200
    assert "revenue" not in summary.json()
    assert revenue.status_code == 403


def test_master_load_counts_active_assignments(client, make_user, db, login):
    director = make_user(Role.director, "an-load-director")
    master = make_user(Role.master, "an-load-master")
    first = _order(db, director.id, "SD-2026-700007")
    second = _order(db, director.id, "SD-2026-700008")
    _assign(db, first, master.id, director.id)
    _assign(db, second, master.id, director.id)
    _work(db, first, master.id, "1000.00")
    login(director.username)

    response = client.get("/api/analytics/master-load")

    assert response.status_code == 200, response.text
    items = response.json()["items"]
    row = next(item for item in items if item["master_id"] == master.id)
    assert row["active_orders"] == 2
    assert row["works_count"] == 1


def test_master_load_respects_date_range(client, make_user, db, login):
    director = make_user(Role.director, "an-load-range-director")
    master = make_user(Role.master, "an-load-range-master")
    order = _order(db, director.id, "SD-2026-700020")
    _assign(db, order, master.id, director.id)
    _work(db, order, master.id, "1000.00", performed_at=datetime.now(UTC))
    _work(
        db,
        order,
        master.id,
        "2000.00",
        performed_at=datetime.now(UTC) - timedelta(days=40),
    )
    login(director.username)

    response = client.get(
        "/api/analytics/master-load",
        params={
            "date_from": (date.today() - timedelta(days=2)).isoformat(),
            "date_to": date.today().isoformat(),
        },
    )

    assert response.status_code == 200, response.text
    row = next(
        item for item in response.json()["items"] if item["master_id"] == master.id
    )
    assert row["works_count"] == 1


def test_master_sees_only_own_stats(client, make_user, db, login):
    director = make_user(Role.director, "an-own-director")
    master = make_user(Role.master, "an-own-master")
    own = _order(db, director.id, "SD-2026-700009")
    _assign(db, own, master.id, director.id)
    _order(db, director.id, "SD-2026-700010")
    login(master.username)

    summary = client.get("/api/analytics/summary")
    load = client.get("/api/analytics/master-load")

    assert summary.status_code == 200
    assert summary.json()["created_count"] == 1
    assert summary.json()["orders_by_status"]["new"] == 1
    assert load.status_code == 200
    assert [item["master_id"] for item in load.json()["items"]] == [master.id]


def test_empty_database_returns_zeros(client, make_user, login):
    make_user(Role.director, "an-empty")
    login("an-empty")

    summary = client.get("/api/analytics/summary")
    load = client.get("/api/analytics/master-load")
    revenue = client.get("/api/analytics/revenue")

    assert summary.status_code == 200
    body = summary.json()
    assert body["created_count"] == 0
    assert set(body["orders_by_status"].values()) == {0}
    assert body["recent_orders"] == []
    assert body["attention_orders"] == []
    assert load.json()["items"] == []
    assert revenue.json()["revenue"] == "0.00"


def test_invalid_period_422(client, make_user, login):
    director = make_user(Role.director, "an-invalid")
    login(director.username)
    response = client.get(
        "/api/analytics/summary",
        params={"date_from": date.today().isoformat(), "date_to": (date.today() - timedelta(days=1)).isoformat()},
    )
    assert response.status_code == 422


def test_attention_orders(client, make_user, db, login):
    director = make_user(Role.director, "an-attention")
    old = _order(
        db,
        director.id,
        "SD-2026-700011",
        OrderStatus.estimate_pending,
        created_at=datetime.now(UTC) - timedelta(days=5),
    )
    db.refresh(old)
    login(director.username)

    response = client.get("/api/analytics/summary")

    assert response.status_code == 200
    assert response.json()["attention_orders"][0]["id"] == old.id
