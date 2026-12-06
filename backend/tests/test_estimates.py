from datetime import datetime, UTC
from decimal import Decimal

from sqlalchemy import func, select

from app.db.enums import (
    DeviceType,
    OrderPartStatus,
    OrderStatus,
    Role,
)
from app.db.models.audit_log import AuditLog
from app.db.models.client import Client
from app.db.models.device import Device
from app.db.models.order import RepairOrder
from app.db.models.order_assignment import OrderAssignment
from app.db.models.order_part import OrderPart
from app.db.models.part import Part
from app.db.models.repair_work import RepairWork

TEST_PASSWORD = "Password123!"


def _login(client, username: str) -> None:
    response = client.post(
        "/api/auth/login", json={"username": username, "password": TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text


def _order(db, author_id: int, master_id: int | None = None) -> RepairOrder:
    client_row = Client(full_name="Клиент Оценки", phone="+79995551001")
    db.add(client_row)
    db.flush()
    device = Device(
        client_id=client_row.id,
        type=DeviceType.laptop,
        brand="Lenovo",
        model="ThinkPad",
    )
    db.add(device)
    db.flush()
    order = RepairOrder(
        number="SD-2026-700001",
        client_id=client_row.id,
        device_id=device.id,
        reported_problem="Не включается",
        created_by=author_id,
        status=OrderStatus.diagnostics,
    )
    db.add(order)
    db.flush()
    if master_id is not None:
        db.add(
            OrderAssignment(
                order_id=order.id, master_id=master_id, assigned_by=author_id
            )
        )
    db.commit()
    db.refresh(order)
    return order


def _work(db, order_id: int, executor_id: int, cost: str, title: str = "Ремонт"):
    row = RepairWork(
        order_id=order_id,
        title=title,
        executor_id=executor_id,
        performed_at=datetime.now(UTC),
        cost=cost,
    )
    db.add(row)
    db.commit()
    return row


def _part(
    db, order_id: int, user_id: int, price: str = "2000.00", quantity: int = 1
):
    record = Part(
        name="Клавиатура",
        sku=f"EST-{order_id}-{quantity}",
        category="Клавиатуры",
        unit="шт",
        purchase_price="1000.00",
        sale_price=price,
        quantity_on_hand=10,
    )
    db.add(record)
    db.flush()
    order_part = OrderPart(
        order_id=order_id,
        part_id=record.id,
        quantity=quantity,
        unit_sale_price=price,
        unit_purchase_price="1000.00",
        status=OrderPartStatus.approved,
        requested_by=user_id,
        decided_by=user_id,
        decided_at=datetime.now(UTC),
    )
    db.add(order_part)
    db.commit()
    db.refresh(order_part)
    return order_part


def test_master_proposes_estimate_with_totals(client, login, make_user, db):
    director = make_user(Role.director, "est-director")
    master = make_user(Role.master, "est-master")
    order = _order(db, director.id, master.id)
    _work(db, order.id, master.id, "3000.00")
    _part(db, order.id, master.id, price="2000.00", quantity=2)
    login(master.username)

    response = client.post(f"/api/orders/{order.id}/estimates", json={})

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "pending"
    assert body["works_total"] == "3000.00"
    assert body["parts_total"] == "4000.00"
    assert body["total"] == "7000.00"


def test_only_one_pending_estimate_409(client, login, make_user, db):
    director = make_user(Role.director, "est-pending-director")
    master = make_user(Role.master, "est-pending-master")
    order = _order(db, director.id, master.id)
    _work(db, order.id, master.id, "1000.00")
    login(master.username)
    assert client.post(f"/api/orders/{order.id}/estimates", json={}).status_code == 201

    response = client.post(f"/api/orders/{order.id}/estimates", json={})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "estimate_pending_exists"


def test_master_cannot_approve_own_estimate_403(client, login, make_user, db):
    director = make_user(Role.director, "est-self-director")
    master = make_user(Role.master, "est-self-master")
    order = _order(db, director.id, master.id)
    _work(db, order.id, master.id, "1000.00")
    login(master.username)
    estimate_id = client.post(
        f"/api/orders/{order.id}/estimates", json={}
    ).json()["id"]

    response = client.post(f"/api/estimates/{estimate_id}/approve", json={})

    assert response.status_code == 403


def test_manager_approves_sets_approved_total(client, login, make_user, db):
    director = make_user(Role.director, "est-approve-director")
    master = make_user(Role.master, "est-approve-master")
    manager = make_user(Role.manager, "est-approve-manager")
    order = _order(db, director.id, master.id)
    _work(db, order.id, master.id, "3000.00")
    _part(db, order.id, master.id, price="2000.00", quantity=2)
    login(master.username)
    estimate_id = client.post(
        f"/api/orders/{order.id}/estimates", json={}
    ).json()["id"]
    login(manager.username)

    response = client.post(f"/api/estimates/{estimate_id}/approve", json={})

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "approved"
    detail = client.get(f"/api/orders/{order.id}").json()
    assert Decimal(str(detail["finance"]["approved_total"])) == Decimal("7000.00")


def test_approve_twice_idempotent_no_duplicate_audit(
    client, login, make_user, db
):
    director = make_user(Role.director, "est-twice-director")
    master = make_user(Role.master, "est-twice-master")
    manager = make_user(Role.manager, "est-twice-manager")
    order = _order(db, director.id, master.id)
    _work(db, order.id, master.id, "1000.00")
    login(master.username)
    estimate_id = client.post(
        f"/api/orders/{order.id}/estimates", json={}
    ).json()["id"]
    login(manager.username)

    first = client.post(f"/api/estimates/{estimate_id}/approve", json={})
    second = client.post(f"/api/estimates/{estimate_id}/approve", json={})

    assert first.status_code == 200
    assert second.status_code == 200
    audit_count = db.scalar(
        select(func.count(AuditLog.id)).where(
            AuditLog.action == "estimate.approved", AuditLog.entity_id == estimate_id
        )
    )
    assert audit_count == 1


def test_new_proposal_after_approval_requires_manager_approval(
    client, login, make_user, db
):
    director = make_user(Role.director, "est-new-director")
    master = make_user(Role.master, "est-new-master")
    manager = make_user(Role.manager, "est-new-manager")
    order = _order(db, director.id, master.id)
    work = _work(db, order.id, master.id, "1000.00")
    login(master.username)
    first_id = client.post(
        f"/api/orders/{order.id}/estimates", json={}
    ).json()["id"]
    login(manager.username)
    client.post(f"/api/estimates/{first_id}/approve", json={})
    work.cost = "2500.00"
    db.commit()

    login(master.username)
    proposed = client.post(f"/api/orders/{order.id}/estimates", json={})
    assert proposed.status_code == 201, proposed.text
    login(manager.username)
    detail = client.get(f"/api/orders/{order.id}").json()
    assert Decimal(str(detail["finance"]["approved_total"])) == Decimal("1000.00")

    response = client.post(
        f"/api/estimates/{proposed.json()['id']}/approve", json={}
    )

    assert response.status_code == 200
    detail = client.get(f"/api/orders/{order.id}").json()
    assert Decimal(str(detail["finance"]["approved_total"])) == Decimal("2500.00")


def test_rejected_estimate_keeps_history(client, login, make_user, db):
    director = make_user(Role.director, "est-reject-director")
    master = make_user(Role.master, "est-reject-master")
    manager = make_user(Role.manager, "est-reject-manager")
    order = _order(db, director.id, master.id)
    _work(db, order.id, master.id, "1200.00")
    login(master.username)
    estimate_id = client.post(
        f"/api/orders/{order.id}/estimates", json={}
    ).json()["id"]
    login(manager.username)

    response = client.post(
        f"/api/estimates/{estimate_id}/reject",
        json={"comment": "Слишком дорого"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "rejected"
    history = client.get(f"/api/orders/{order.id}/estimates").json()["items"]
    assert [row["id"] for row in history] == [estimate_id]
    detail = client.get(f"/api/orders/{order.id}").json()
    assert detail["finance"]["approved_total"] is None


def _stock_part(db, sku: str, price: str = "1600.00", quantity: int = 5):
    record = Part(
        name="Кулер ноутбука",
        sku=sku,
        category="Охлаждение",
        unit="шт",
        purchase_price="1000.00",
        sale_price=price,
        quantity_on_hand=quantity,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def _request_part(client, order_id: int, part_id: int, quantity: int = 1):
    return client.post(
        f"/api/orders/{order_id}/parts",
        json={"part_id": part_id, "quantity": quantity},
    )


def _estimates(client, order_id: int) -> list[dict]:
    return client.get(f"/api/orders/{order_id}/estimates").json()["items"]


def _approve_estimate(client, estimate_id: int):
    return client.post(f"/api/estimates/{estimate_id}/approve", json={})


def _propose(client, order_id: int):
    return client.post(f"/api/orders/{order_id}/estimates", json={})


def test_propose_blocked_while_part_request_pending(client, login, make_user, db):
    director = make_user(Role.director, "est-hold-director")
    master = make_user(Role.master, "est-hold-master")
    manager = make_user(Role.manager, "est-hold-manager")
    order = _order(db, director.id, master.id)
    _work(db, order.id, master.id, "1000.00")
    part = _stock_part(db, "EST-HOLD-1")
    login(master.username)
    requested = _request_part(client, order.id, part.id)
    assert requested.status_code == 201, requested.text

    response = _propose(client, order.id)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "pending_parts"
    login(manager.username)
    detail = client.get(f"/api/orders/{order.id}").json()
    assert detail["finance"]["approved_total"] is None
    assert _estimates(client, order.id) == []


def test_approved_estimate_matches_current_composition(client, login, make_user, db):
    director = make_user(Role.director, "est-fresh-director")
    master = make_user(Role.master, "est-fresh-master")
    manager = make_user(Role.manager, "est-fresh-manager")
    order = _order(db, director.id, master.id)
    _work(db, order.id, master.id, "1000.00")
    part = _stock_part(db, "EST-FRESH-1")
    login(master.username)
    requested = _request_part(client, order.id, part.id)
    assert requested.status_code == 201, requested.text
    login(manager.username)
    approved_part = client.post(
        f"/api/orders/{order.id}/parts/{requested.json()['id']}/approve"
    )
    assert approved_part.status_code == 200, approved_part.text

    login(master.username)
    proposed = _propose(client, order.id)
    assert proposed.status_code == 201, proposed.text
    assert proposed.json()["total"] == "2600.00"
    login(manager.username)
    approved = _approve_estimate(client, proposed.json()["id"])
    assert approved.status_code == 200, approved.text

    finance = client.get(f"/api/orders/{order.id}/finance").json()
    assert finance["approved_total"] == "2600.00"
    assert finance["balance"] == "2600.00"
    assert Decimal(finance["works_total"]) + Decimal(
        finance["parts_total"]
    ) == Decimal(finance["approved_total"])

    login(master.username)
    diagnostic = client.post(
        f"/api/orders/{order.id}/diagnostics", json={"description": "Осмотр"}
    )
    assert diagnostic.status_code == 201, diagnostic.text
    login(manager.username)
    for status in ("estimate_pending", "in_repair", "ready"):
        moved = client.post(
            f"/api/orders/{order.id}/status", json={"status": status}
        )
        assert moved.status_code == 200, moved.text

    act = client.get(f"/api/orders/{order.id}/documents/act")
    assert act.status_code == 200, act.text
    assert "2600.00 ₽" in act.text
    card = client.get(f"/api/orders/{order.id}").json()
    assert Decimal(str(card["finance"]["approved_total"])) == Decimal("2600.00")


def test_part_approval_after_approved_estimate_resets_total(
    client, login, make_user, db
):
    director = make_user(Role.director, "est-late-part-director")
    master = make_user(Role.master, "est-late-part-master")
    manager = make_user(Role.manager, "est-late-part-manager")
    order = _order(db, director.id, master.id)
    _work(db, order.id, master.id, "1000.00")
    login(master.username)
    first_id = _propose(client, order.id).json()["id"]
    login(manager.username)
    assert _approve_estimate(client, first_id).status_code == 200
    assert client.get(f"/api/orders/{order.id}/finance").json()[
        "approved_total"
    ] == "1000.00"

    part = _stock_part(db, "EST-LATE-1")
    login(master.username)
    requested = _request_part(client, order.id, part.id)
    login(manager.username)
    approved_part = client.post(
        f"/api/orders/{order.id}/parts/{requested.json()['id']}/approve"
    )

    assert approved_part.status_code == 200, approved_part.text
    finance = client.get(f"/api/orders/{order.id}/finance").json()
    assert finance["approved_total"] is None
    assert finance["balance"] is None
    statuses = {row["id"]: row["status"] for row in _estimates(client, order.id)}
    assert statuses[first_id] == "superseded"

    login(master.username)
    second = _propose(client, order.id)
    assert second.status_code == 201, second.text
    assert second.json()["total"] == "2600.00"
    login(manager.username)
    assert _approve_estimate(client, second.json()["id"]).status_code == 200
    finance = client.get(f"/api/orders/{order.id}/finance").json()
    assert finance["approved_total"] == "2600.00"
    assert finance["balance"] == "2600.00"


def test_work_added_after_approved_estimate_resets_total(
    client, login, make_user, db
):
    director = make_user(Role.director, "est-late-work-director")
    master = make_user(Role.master, "est-late-work-master")
    manager = make_user(Role.manager, "est-late-work-manager")
    order = _order(db, director.id, master.id)
    _work(db, order.id, master.id, "1000.00")
    login(master.username)
    first_id = _propose(client, order.id).json()["id"]
    login(manager.username)
    assert _approve_estimate(client, first_id).status_code == 200

    extra = client.post(
        f"/api/orders/{order.id}/works",
        json={"title": "Дополнительная работа", "executor_id": master.id, "cost": "500.00"},
    )

    assert extra.status_code == 201, extra.text
    finance = client.get(f"/api/orders/{order.id}/finance").json()
    assert finance["approved_total"] is None
    statuses = {row["id"]: row["status"] for row in _estimates(client, order.id)}
    assert statuses[first_id] == "superseded"

    login(master.username)
    second = _propose(client, order.id)
    assert second.status_code == 201, second.text
    assert second.json()["total"] == "1500.00"
    login(manager.username)
    assert _approve_estimate(client, second.json()["id"]).status_code == 200
    finance = client.get(f"/api/orders/{order.id}/finance").json()
    assert finance["approved_total"] == "1500.00"


def test_approve_rejects_stale_proposal(client, login, make_user, db):
    director = make_user(Role.director, "est-stale-director")
    master = make_user(Role.master, "est-stale-master")
    manager = make_user(Role.manager, "est-stale-manager")
    order = _order(db, director.id, master.id)
    work = _work(db, order.id, master.id, "1000.00")
    login(master.username)
    proposed = _propose(client, order.id)
    work.cost = Decimal("2500.00")
    db.commit()

    login(manager.username)
    response = _approve_estimate(client, proposed.json()["id"])

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "estimate_stale"
    finance = client.get(f"/api/orders/{order.id}/finance").json()
    assert finance["approved_total"] is None
    assert _estimates(client, order.id)[0]["status"] == "pending"


def test_work_change_invalidates_pending_proposal(client, login, make_user, db):
    director = make_user(Role.director, "est-stale-open-director")
    master = make_user(Role.master, "est-stale-open-master")
    manager = make_user(Role.manager, "est-stale-open-manager")
    order = _order(db, director.id, master.id)
    _work(db, order.id, master.id, "1000.00")
    login(master.username)
    stale_id = _propose(client, order.id).json()["id"]
    login(manager.username)
    added = client.post(
        f"/api/orders/{order.id}/works",
        json={"title": "Дополнительная работа", "executor_id": master.id, "cost": "500.00"},
    )
    assert added.status_code == 201, added.text

    statuses = {row["id"]: row["status"] for row in _estimates(client, order.id)}
    assert statuses[stale_id] == "superseded"

    login(master.username)
    fresh = _propose(client, order.id)
    assert fresh.status_code == 201, fresh.text
    assert fresh.json()["total"] == "1500.00"


def test_reduced_work_after_payment_requires_refund(client, login, make_user, db):
    director = make_user(Role.director, "est-refund-director")
    master = make_user(Role.master, "est-refund-master")
    manager = make_user(Role.manager, "est-refund-manager")
    order = _order(db, director.id, master.id)
    work = _work(db, order.id, master.id, "2000.00")
    login(master.username)
    first_id = _propose(client, order.id).json()["id"]
    login(manager.username)
    assert _approve_estimate(client, first_id).status_code == 200
    paid = client.post(
        f"/api/orders/{order.id}/payments",
        headers={"Idempotency-Key": "est-refund-payment"},
        json={"amount": "2000.00", "method": "cash"},
    )
    assert paid.status_code == 201, paid.text

    reduced = client.patch(f"/api/works/{work.id}", json={"cost": "500.00"})
    assert reduced.status_code == 200, reduced.text
    login(master.username)
    second = _propose(client, order.id)
    assert second.status_code == 201, second.text
    assert second.json()["total"] == "500.00"
    login(manager.username)

    blocked = _approve_estimate(client, second.json()["id"])
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "refund_required"
    assert client.get(f"/api/orders/{order.id}/finance").json()[
        "approved_total"
    ] is None

    payment_id = client.get(f"/api/orders/{order.id}/payments").json()["items"][0][
        "id"
    ]
    refund = client.post(
        f"/api/payments/{payment_id}/refunds",
        headers={"Idempotency-Key": "est-refund-return"},
        json={"amount": "1500.00", "reason": "Снижение стоимости работ"},
    )
    assert refund.status_code == 201, refund.text

    approved = _approve_estimate(client, second.json()["id"])
    assert approved.status_code == 200, approved.text
    finance = client.get(f"/api/orders/{order.id}/finance").json()
    assert finance["approved_total"] == "500.00"
    assert finance["paid_total"] == "500.00"
    assert finance["balance"] == "0.00"
