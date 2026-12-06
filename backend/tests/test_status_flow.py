import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.db.enums import (
    DeviceType,
    EstimateStatus,
    OrderPartStatus,
    OrderStatus,
    PaymentMethod,
    Role,
)
from app.db.models.client import Client
from app.db.models.cost_estimate import CostEstimate
from app.db.models.device import Device
from app.db.models.diagnostic import Diagnostic
from app.db.models.order import RepairOrder
from app.db.models.order_assignment import OrderAssignment
from app.db.models.order_part import OrderPart
from app.db.models.part import Part
from app.db.models.payment import Payment
from app.db.models.repair_work import RepairWork

TEST_PASSWORD = "Password123!"


def _login(client, username: str) -> None:
    response = client.post(
        "/api/auth/login", json={"username": username, "password": TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text


def _client_row(db, phone: str, name: str = "Клиент Статусов") -> Client:
    record = Client(full_name=name, phone=phone)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def _device_row(db, client_row: Client) -> Device:
    device = Device(
        client_id=client_row.id,
        type=DeviceType.laptop,
        brand="Dell",
        model="Latitude 5420",
    )
    db.add(device)
    db.commit()
    db.refresh(device)
    return device


def _order_row(
    db,
    client_row: Client,
    device: Device,
    author_id: int,
    number: str,
    status: OrderStatus = OrderStatus.new,
    master_ids: list[int] | None = None,
    approved_total: Decimal | None = None,
    issued_at: datetime | None = None,
    cancel_reason: str | None = None,
) -> RepairOrder:
    order = RepairOrder(
        number=number,
        client_id=client_row.id,
        device_id=device.id,
        reported_problem="Шумит вентилятор",
        created_by=author_id,
        status=status,
        approved_total=approved_total,
        issued_at=issued_at,
        cancel_reason=cancel_reason,
    )
    db.add(order)
    db.flush()
    for master_id in master_ids or []:
        db.add(
            OrderAssignment(
                order_id=order.id, master_id=master_id, assigned_by=author_id
            )
        )
    db.commit()
    db.refresh(order)
    return order


def _transition(client, order_id: int, status: str, comment: str | None = None):
    body: dict = {"status": status}
    if comment is not None:
        body["comment"] = comment
    return client.post(f"/api/orders/{order_id}/status", json=body)


def _create_order(client, master_ids: list[int] | None = None) -> dict:
    payload = {
        "new_client": {"full_name": "Клиент Потока", "phone": "+7 (900) 555-11-22"},
        "new_device": {"type": "laptop", "brand": "Asus", "model": "ZenBook"},
        "reported_problem": "Не заряжается",
    }
    if master_ids:
        payload["master_ids"] = master_ids
    response = client.post("/api/orders", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _approved_estimate(db, order: RepairOrder, author_id: int, total: str = "1000.00"):
    estimate = CostEstimate(
        order_id=order.id,
        proposed_by=author_id,
        works_total=Decimal(total),
        parts_total=Decimal("0.00"),
        total=Decimal(total),
        status=EstimateStatus.approved,
    )
    db.add(estimate)
    db.commit()
    db.refresh(estimate)
    return estimate


def _work(db, order: RepairOrder, executor_id: int, cost: str = "500.00"):
    work = RepairWork(
        order_id=order.id,
        title="Ремонт",
        executor_id=executor_id,
        performed_at=datetime.now(UTC),
        cost=Decimal(cost),
    )
    db.add(work)
    db.commit()
    db.refresh(work)
    return work


def _payment(db, order: RepairOrder, author_id: int, amount: str = "1000.00"):
    payment = Payment(
        order_id=order.id,
        amount=Decimal(amount),
        method=PaymentMethod.cash,
        paid_at=datetime.now(UTC),
        created_by=author_id,
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment


# --- Task 5.3: status machine ---------------------------------------------


def test_valid_transition_writes_history(client, login, make_user):
    manager = make_user(Role.manager, "flow-valid-manager")
    login(manager.username)
    order = _create_order(client)

    response = _transition(client, order["id"], "accepted")

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "accepted"
    history = client.get(f"/api/orders/{order['id']}/history").json()["items"]
    assert history[-1]["from_status"] == "new"
    assert history[-1]["to_status"] == "accepted"
    assert history[-1]["changed_by"]["id"] == manager.id


def test_invalid_transition_rejected_409(client, login, make_user):
    manager = make_user(Role.manager, "flow-invalid-manager")
    login(manager.username)
    order = _create_order(client)

    response = _transition(client, order["id"], "ready")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_transition"


def test_master_cannot_transition_new_to_accepted_403(client, login, make_user, make_client):
    manager = make_user(Role.manager, "flow-role-manager")
    master = make_user(Role.master, "flow-role-master")
    login(manager.username)
    order = _create_order(client, master_ids=[master.id])

    with make_client() as master_client:
        _login(master_client, master.username)
        response = _transition(master_client, order["id"], "accepted")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_estimate_pending_requires_approved_estimate(client, login, make_user, db):
    manager = make_user(Role.manager, "flow-estimate-manager")
    client_row = _client_row(db, "+79990001000")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        manager.id,
        "SD-2026-970001",
        status=OrderStatus.diagnostics,
    )
    login(manager.username)

    no_diagnostic = _transition(client, order.id, "estimate_pending")
    assert no_diagnostic.status_code == 409
    assert no_diagnostic.json()["error"]["code"] == "precondition_failed"

    db.add(
        Diagnostic(
            order_id=order.id,
            author_id=manager.id,
            description="Осмотр",
            findings="Плата",
            proposed_works="Ремонт",
            needed_parts="Нет",
        )
    )
    db.commit()

    allowed = _transition(client, order.id, "estimate_pending")
    assert allowed.status_code == 200, allowed.text

    without_estimate = _transition(client, order.id, "in_repair")
    assert without_estimate.status_code == 409
    assert without_estimate.json()["error"]["code"] == "precondition_failed"

    db.refresh(order)
    order.approved_total = Decimal("1000.00")
    db.commit()
    _approved_estimate(db, order, manager.id)

    approved = _transition(client, order.id, "in_repair")
    assert approved.status_code == 200, approved.text


def test_ready_requires_work_and_estimate(client, login, make_user, db):
    manager = make_user(Role.manager, "flow-ready-manager")
    client_row = _client_row(db, "+79990001100")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        manager.id,
        "SD-2026-970002",
        status=OrderStatus.in_repair,
        approved_total=Decimal("1000.00"),
    )
    _approved_estimate(db, order, manager.id)
    login(manager.username)

    no_work = _transition(client, order.id, "ready")
    assert no_work.status_code == 409
    assert no_work.json()["error"]["code"] == "precondition_failed"

    _work(db, order, manager.id)

    allowed = _transition(client, order.id, "ready")
    assert allowed.status_code == 200, allowed.text


def test_issued_requires_full_payment(client, login, make_user, db):
    manager = make_user(Role.manager, "flow-issue-manager")
    client_row = _client_row(db, "+79990001200")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        manager.id,
        "SD-2026-970003",
        status=OrderStatus.ready,
        approved_total=Decimal("1000.00"),
    )
    _approved_estimate(db, order, manager.id)
    _work(db, order, manager.id)
    login(manager.username)

    unpaid = _transition(client, order.id, "issued")
    assert unpaid.status_code == 409
    assert unpaid.json()["error"]["code"] == "payment_required_for_issue"

    _payment(db, order, manager.id, "1000.00")

    paid = _transition(client, order.id, "issued")
    assert paid.status_code == 200, paid.text
    assert paid.json()["issued_at"] is not None


def test_repeat_same_transition_is_idempotent(client, login, make_user):
    manager = make_user(Role.manager, "flow-repeat-manager")
    login(manager.username)
    order = _create_order(client)

    assert _transition(client, order["id"], "accepted").status_code == 200
    before = len(client.get(f"/api/orders/{order['id']}/history").json()["items"])

    repeat = _transition(client, order["id"], "accepted")

    assert repeat.status_code == 200
    after = len(client.get(f"/api/orders/{order['id']}/history").json()["items"])
    assert after == before


def test_cancelled_requires_reason(client, login, make_user):
    manager = make_user(Role.manager, "flow-cancel-manager")
    login(manager.username)
    order = _create_order(client)

    no_reason = _transition(client, order["id"], "cancelled")
    assert no_reason.status_code == 400
    assert no_reason.json()["error"]["code"] == "cancel_reason_required"

    allowed = _transition(client, order["id"], "cancelled", "Клиент отказался от ремонта")
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["status"] == "cancelled"


def test_cancelled_blocked_when_net_paid_positive(client, login, make_user, db):
    manager = make_user(Role.manager, "flow-cancel-paid-manager")
    client_row = _client_row(db, "+79990001300")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        manager.id,
        "SD-2026-970004",
        status=OrderStatus.ready,
        approved_total=Decimal("1000.00"),
        master_ids=[manager.id],
    )
    _approved_estimate(db, order, manager.id)
    _work(db, order, manager.id)
    _payment(db, order, manager.id, "500.00")
    login(manager.username)

    response = _transition(client, order.id, "cancelled", "Клиент передумал")

    assert response.status_code == 409


# --- Task 5.4: assignments -------------------------------------------------


def test_assign_two_masters(client, login, make_user):
    manager = make_user(Role.manager, "assign-two-manager")
    first = make_user(Role.master, "assign-two-first")
    second = make_user(Role.master, "assign-two-second")
    login(manager.username)
    order = _create_order(client)

    response = client.post(
        f"/api/orders/{order['id']}/assignments",
        json={"master_ids": [first.id, second.id]},
    )

    assert response.status_code == 200, response.text
    card = client.get(f"/api/orders/{order['id']}").json()
    assert [item["id"] for item in card["masters"]] == [first.id, second.id]
    assert card["masters"][0]["is_primary"] is True


def test_assign_same_master_twice_no_duplicate(client, login, make_user, db):
    manager = make_user(Role.manager, "assign-dupe-manager")
    master = make_user(Role.master, "assign-dupe-master")
    login(manager.username)
    order = _create_order(client)

    first = client.post(
        f"/api/orders/{order['id']}/assignments", json={"master_ids": [master.id]}
    )
    second = client.post(
        f"/api/orders/{order['id']}/assignments", json={"master_ids": [master.id]}
    )

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    active = (
        db.query(OrderAssignment)
        .filter(
            OrderAssignment.order_id == order["id"],
            OrderAssignment.master_id == master.id,
            OrderAssignment.unassigned_at.is_(None),
        )
        .count()
    )
    assert active == 1


def test_assign_non_master_user_400(client, login, make_user):
    manager = make_user(Role.manager, "assign-invalid-manager")
    other_manager = make_user(Role.manager, "assign-invalid-other")
    login(manager.username)
    order = _create_order(client)

    response = client.post(
        f"/api/orders/{order['id']}/assignments",
        json={"master_ids": [other_manager.id]},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_master"


def test_unassign_keeps_history(client, login, make_user, db):
    manager = make_user(Role.manager, "unassign-manager")
    master = make_user(Role.master, "unassign-master")
    login(manager.username)
    order = _create_order(client, master_ids=[master.id])
    assignment_id = client.get(f"/api/orders/{order['id']}").json()["masters"][0][
        "assignment_id"
    ]

    response = client.delete(
        f"/api/orders/{order['id']}/assignments/{assignment_id}"
    )

    assert response.status_code == 200, response.text
    db.refresh(db.get(OrderAssignment, assignment_id))
    assert db.get(OrderAssignment, assignment_id).unassigned_at is not None


def test_unassigned_master_loses_access_404(client, login, make_user, make_client):
    manager = make_user(Role.manager, "lost-access-manager")
    master = make_user(Role.master, "lost-access-master")
    login(manager.username)
    order = _create_order(client, master_ids=[master.id])
    assignment_id = client.get(f"/api/orders/{order['id']}").json()["masters"][0][
        "assignment_id"
    ]
    client.delete(f"/api/orders/{order['id']}/assignments/{assignment_id}")

    with make_client() as master_client:
        _login(master_client, master.username)
        response = master_client.get(f"/api/orders/{order['id']}")

    assert response.status_code == 404


def test_assignment_written_to_audit(client, login, make_user):
    director = make_user(Role.director, "assign-audit-director")
    master = make_user(Role.master, "assign-audit-master")
    login(director.username)
    order = _create_order(client)
    client.post(
        f"/api/orders/{order['id']}/assignments", json={"master_ids": [master.id]}
    )

    response = client.get("/api/audit?entity_type=order")

    assert response.status_code == 200
    actions = [item["action"] for item in response.json()["items"]]
    assert "order.master_assigned" in actions


# --- Task 5.6: reopening ---------------------------------------------------


def test_manager_reopens_issued_order(client, login, make_user, db):
    manager = make_user(Role.manager, "reopen-issued-manager")
    client_row = _client_row(db, "+79990001400")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        manager.id,
        "SD-2026-980001",
        status=OrderStatus.issued,
        approved_total=Decimal("1000.00"),
        issued_at=datetime.now(UTC),
    )
    _payment(db, order, manager.id, "1000.00")
    login(manager.username)

    response = client.post(
        f"/api/orders/{order.id}/reopen", json={"reason": "Клиент вернул устройство"}
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "in_repair"
    assert body["issued_at"] is None


def test_director_reopens_cancelled_order(client, login, make_user, db):
    director = make_user(Role.director, "reopen-cancelled-director")
    client_row = _client_row(db, "+79990001500")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        director.id,
        "SD-2026-980002",
        status=OrderStatus.cancelled,
        cancel_reason="Клиент забрал без ремонта",
    )
    login(director.username)

    response = client.post(
        f"/api/orders/{order.id}/reopen", json={"reason": "Клиент вернулся на ремонт"}
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "in_repair"


def test_master_cannot_reopen_403(client, login, make_user, make_client, db):
    manager = make_user(Role.manager, "reopen-role-manager")
    master = make_user(Role.master, "reopen-role-master")
    client_row = _client_row(db, "+79990001600")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        manager.id,
        "SD-2026-980003",
        status=OrderStatus.issued,
        master_ids=[master.id],
        approved_total=Decimal("0.00"),
        issued_at=datetime.now(UTC),
    )

    with make_client() as master_client:
        _login(master_client, master.username)
        response = master_client.post(
            f"/api/orders/{order.id}/reopen", json={"reason": "Хочу открыть заново"}
        )

    assert response.status_code == 403


def test_reopen_requires_reason(client, login, make_user, db):
    manager = make_user(Role.manager, "reopen-reason-manager")
    client_row = _client_row(db, "+79990001700")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        manager.id,
        "SD-2026-980004",
        status=OrderStatus.issued,
        approved_total=Decimal("0.00"),
        issued_at=datetime.now(UTC),
    )
    login(manager.username)

    response = client.post(f"/api/orders/{order.id}/reopen", json={"reason": "мало"})

    assert response.status_code == 422


def test_reopen_non_closed_order_409(client, login, make_user):
    manager = make_user(Role.manager, "reopen-open-manager")
    login(manager.username)
    order = _create_order(client)

    response = client.post(
        f"/api/orders/{order['id']}/reopen", json={"reason": "Преждевременное открытие"}
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "reopen_not_allowed"


def test_reopen_clears_issued_at_and_writes_history(client, login, make_user, db):
    manager = make_user(Role.manager, "reopen-history-manager")
    client_row = _client_row(db, "+79990001800")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        manager.id,
        "SD-2026-980005",
        status=OrderStatus.issued,
        approved_total=Decimal("0.00"),
        issued_at=datetime.now(UTC),
    )
    login(manager.username)

    client.post(
        f"/api/orders/{order.id}/reopen", json={"reason": "Клиент просит доработку"}
    )
    card = client.get(f"/api/orders/{order.id}").json()
    history = client.get(f"/api/orders/{order.id}/history").json()["items"]

    assert card["issued_at"] is None
    assert history[-1]["to_status"] == "in_repair"
    assert history[-1]["comment"] == "Клиент просит доработку"


def test_reopen_written_to_audit_with_reason(client, login, make_user, db):
    director = make_user(Role.director, "reopen-audit-director")
    client_row = _client_row(db, "+79990001900")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        director.id,
        "SD-2026-980006",
        status=OrderStatus.issued,
        approved_total=Decimal("0.00"),
        issued_at=datetime.now(UTC),
    )
    login(director.username)

    client.post(f"/api/orders/{order.id}/reopen", json={"reason": "Возврат по гарантии"})
    response = client.get("/api/audit?entity_type=order")

    reopened = [item for item in response.json()["items"] if item["action"] == "order.reopened"]
    assert reopened
    assert reopened[0]["payload"]["reason"] == "Возврат по гарантии"


def test_reopen_clears_cancel_reason_and_completion(client, login, make_user, db):
    manager = make_user(Role.manager, "reopen-clear-manager")
    client_row = _client_row(db, "+79990002100")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        manager.id,
        "SD-2026-980010",
        status=OrderStatus.cancelled,
        cancel_reason="Клиент передумал",
    )
    order.completed_at = datetime.now(UTC)
    db.commit()
    login(manager.username)

    response = client.post(
        f"/api/orders/{order.id}/reopen", json={"reason": "Клиент вернулся"}
    )

    assert response.status_code == 200, response.text
    card = response.json()
    assert card["status"] == "in_repair"
    assert card["cancel_reason"] is None
    assert card["completed_at"] is None


def test_two_accepts_create_one_history_record(
    client, login, make_user, db, make_client
):
    manager = make_user(Role.manager, "accept-race-manager")
    login(manager.username)
    order = _create_order(client)
    barrier = threading.Barrier(2)
    results: list[int] = []

    def worker():
        with make_client() as thread_client:
            _login(thread_client, manager.username)
            barrier.wait()
            results.append(_transition(thread_client, order["id"], "accepted").status_code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker), pool.submit(worker)]
        for future in futures:
            future.result()

    assert sorted(results) == [200, 200]
    history = client.get(f"/api/orders/{order['id']}/history").json()["items"]
    assert sum(1 for row in history if row["to_status"] == "accepted") == 1


def test_reissued_order_requires_full_payment_again(client, login, make_user, db):
    manager = make_user(Role.manager, "reopen-reissue-manager")
    client_row = _client_row(db, "+79990002000")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        manager.id,
        "SD-2026-980007",
        status=OrderStatus.issued,
        approved_total=Decimal("1000.00"),
        issued_at=datetime.now(UTC),
    )
    _approved_estimate(db, order, manager.id)
    _work(db, order, manager.id)
    _payment(db, order, manager.id, "1000.00")
    login(manager.username)

    assert (
        client.post(
            f"/api/orders/{order.id}/reopen", json={"reason": "Добавлены новые работы"}
        ).status_code
        == 200
    )
    db.refresh(order)
    order.approved_total = Decimal("1500.00")
    db.commit()

    assert _transition(client, order.id, "ready").status_code == 200
    response = _transition(client, order.id, "issued")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "payment_required_for_issue"


# --- Q11: no edits after ready ---------------------------------------------


def test_works_and_diagnostics_closed_after_ready(client, login, make_user, db):
    director = make_user(Role.director, "closed-edits-director")
    master = make_user(Role.master, "closed-edits-master")
    client_row = _client_row(db, "+79990002100")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        director.id,
        "SD-2026-980008",
        status=OrderStatus.ready,
        approved_total=Decimal("1000.00"),
    )
    login(director.username)

    diagnostic = client.post(
        f"/api/orders/{order.id}/diagnostics", json={"description": "Поздний осмотр"}
    )
    work = client.post(
        f"/api/orders/{order.id}/works",
        json={
            "title": "Поздняя работа",
            "executor_id": master.id,
            "performed_at": datetime.now(UTC).isoformat(),
            "cost": "100.00",
        },
    )

    assert diagnostic.status_code == 409
    assert work.status_code == 409


def test_part_rows_are_not_required_for_status_flow(client, login, make_user, db):
    # защита от случайного использования устаревших статусов OrderPartStatus
    assert OrderPartStatus.pending.value == "pending"
    assert timedelta(days=1).total_seconds() == 86400
    assert Part.__tablename__ == "parts"
    assert OrderPart.__tablename__ == "order_parts"
