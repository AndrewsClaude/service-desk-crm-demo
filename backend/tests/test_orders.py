import re
from datetime import UTC, datetime
from decimal import Decimal

from app.db.enums import DeviceType, OrderStatus, Role
from app.db.models.client import Client
from app.db.models.device import Device
from app.db.models.order import RepairOrder
from app.db.models.order_assignment import OrderAssignment

TEST_PASSWORD = "Password123!"
NUMBER_RE = re.compile(r"^SD-\d{4}-\d{6}$")


def _login(client, username: str) -> None:
    response = client.post(
        "/api/auth/login", json={"username": username, "password": TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text


def _client_row(db, phone: str, name: str = "Клиент Заявки") -> Client:
    record = Client(full_name=name, phone=phone)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def _device_row(db, client_row: Client) -> Device:
    device = Device(
        client_id=client_row.id,
        type=DeviceType.smartphone,
        brand="Samsung",
        model="Galaxy S21",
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
) -> RepairOrder:
    order = RepairOrder(
        number=number,
        client_id=client_row.id,
        device_id=device.id,
        reported_problem="Разбит экран",
        created_by=author_id,
        status=status,
        approved_total=approved_total,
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


def _create_payload(**overrides) -> dict:
    payload = {
        "new_client": {"full_name": "Новый Клиент", "phone": "+7 (900) 111-22-33"},
        "new_device": {
            "type": "laptop",
            "brand": "Lenovo",
            "model": "IdeaPad 5",
            "serial_number": "SN-100",
        },
        "reported_problem": "Не включается после залития",
    }
    payload.update(overrides)
    return payload


def _transition(client, order_id: int, status: str, comment: str | None = None):
    body: dict = {"status": status}
    if comment is not None:
        body["comment"] = comment
    return client.post(f"/api/orders/{order_id}/status", json=body)


def _add_diagnostic(client, order_id: int, **overrides):
    payload = {
        "description": "Не включается",
        "findings": "Следы залития на плате",
        "proposed_works": "Чистка и замена контроллера",
        "needed_parts": "Контроллер питания",
    }
    payload.update(overrides)
    return client.post(f"/api/orders/{order_id}/diagnostics", json=payload)


# --- Task 5.1: creation and numbering -------------------------------------


def test_create_order_generates_unique_number(client, login, make_user):
    manager = make_user(Role.manager, "orders-create-manager")
    login(manager.username)

    response = client.post("/api/orders", json=_create_payload())

    assert response.status_code == 201, response.text
    body = response.json()
    assert NUMBER_RE.match(body["number"]), body["number"]
    assert body["status"] == "new"


def test_20_orders_have_unique_numbers(client, login, make_user):
    manager = make_user(Role.manager, "orders-batch-manager")
    login(manager.username)

    numbers = set()
    for _ in range(20):
        response = client.post("/api/orders", json=_create_payload())
        assert response.status_code == 201, response.text
        numbers.add(response.json()["number"])

    assert len(numbers) == 20


def test_order_with_foreign_client_device_400(client, login, make_user):
    manager = make_user(Role.manager, "orders-foreign-manager")
    login(manager.username)

    first_client = client.post(
        "/api/clients", json={"full_name": "Первый", "phone": "+79990000001"}
    ).json()
    second_client = client.post(
        "/api/clients", json={"full_name": "Второй", "phone": "+79990000002"}
    ).json()
    foreign_device = client.post(
        "/api/devices",
        json={
            "client_id": second_client["id"],
            "type": "laptop",
            "brand": "HP",
            "model": "ProBook",
        },
    ).json()

    response = client.post(
        "/api/orders",
        json={
            "client_id": first_client["id"],
            "device_id": foreign_device["id"],
            "reported_problem": "Трещина корпуса",
        },
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "device_foreign_client"


def test_create_existing_client_with_new_device(client, login, make_user):
    manager = make_user(Role.manager, "orders-existing-device-manager")
    login(manager.username)
    existing = client.post(
        "/api/clients", json={"full_name": "Постоянный Клиент", "phone": "+79997770000"}
    ).json()

    response = client.post(
        "/api/orders",
        json={
            "client_id": existing["id"],
            "new_device": {
                "type": "tablet",
                "brand": "Huawei",
                "model": "MatePad",
            },
            "reported_problem": "Не держит заряд",
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["client"]["id"] == existing["id"]
    assert body["device"]["model"] == "MatePad"


def test_create_with_new_client_and_device_in_one_request(client, login, make_user, db):
    manager = make_user(Role.manager, "orders-inline-manager")
    login(manager.username)

    response = client.post("/api/orders", json=_create_payload())

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["client"]["full_name"] == "Новый Клиент"
    assert body["device"]["model"] == "IdeaPad 5"
    assert db.query(Client).count() == 1


def test_initial_status_is_new_and_history_row_created(client, login, make_user):
    manager = make_user(Role.manager, "orders-history-manager")
    login(manager.username)
    order = client.post("/api/orders", json=_create_payload()).json()

    response = client.get(f"/api/orders/{order['id']}/history")

    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["from_status"] is None
    assert items[0]["to_status"] == "new"
    assert items[0]["changed_by"]["id"] == manager.id


def test_master_can_be_assigned_at_creation(client, login, make_user):
    manager = make_user(Role.manager, "orders-assign-manager")
    master = make_user(Role.master, "orders-assign-master")
    login(manager.username)

    response = client.post("/api/orders", json=_create_payload(master_ids=[master.id]))

    assert response.status_code == 201, response.text
    assert [item["id"] for item in response.json()["masters"]] == [master.id]


# --- Task 5.2: list, filters, role-aware card ------------------------------


def test_master_list_contains_only_assigned(client, login, make_user, make_client, db):
    director = make_user(Role.director, "list-access-director")
    master = make_user(Role.master, "list-access-master")
    client_row = _client_row(db, "+79990000100")
    device = _device_row(db, client_row)
    own = _order_row(
        db, client_row, device, director.id, "SD-2026-910001", master_ids=[master.id]
    )
    _order_row(db, client_row, device, director.id, "SD-2026-910002")

    with make_client() as master_client:
        _login(master_client, master.username)
        response = master_client.get("/api/orders")

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [own.id]


def test_filter_by_status_and_master(client, login, make_user, db):
    manager = make_user(Role.manager, "filter-manager")
    master = make_user(Role.master, "filter-master")
    client_row = _client_row(db, "+79990000200")
    device = _device_row(db, client_row)
    accepted = _order_row(
        db,
        client_row,
        device,
        manager.id,
        "SD-2026-920001",
        status=OrderStatus.accepted,
        master_ids=[master.id],
    )
    _order_row(db, client_row, device, manager.id, "SD-2026-920002")
    login(manager.username)

    by_status = client.get("/api/orders?status=accepted")
    assert [item["id"] for item in by_status.json()["items"]] == [accepted.id]

    by_master = client.get(f"/api/orders?master_id={master.id}")
    assert [item["id"] for item in by_master.json()["items"]] == [accepted.id]


def test_search_by_number_and_client_name(client, login, make_user, db):
    manager = make_user(Role.manager, "orders-search-manager")
    client_row = _client_row(db, "+79990000300", name="Алексей Морозов")
    device = _device_row(db, client_row)
    order = _order_row(db, client_row, device, manager.id, "SD-2026-930001")
    login(manager.username)

    by_number = client.get("/api/orders?q=930001")
    assert [item["id"] for item in by_number.json()["items"]] == [order.id]

    by_name = client.get("/api/orders?q=Морозов")
    assert [item["id"] for item in by_name.json()["items"]] == [order.id]


def test_sort_by_created_at_desc_default(client, login, make_user):
    manager = make_user(Role.manager, "orders-sort-manager")
    login(manager.username)
    first = client.post("/api/orders", json=_create_payload()).json()
    second = client.post("/api/orders", json=_create_payload()).json()

    response = client.get("/api/orders")

    ids = [item["id"] for item in response.json()["items"]]
    assert ids == [second["id"], first["id"]]


def test_pagination_total_correct(client, login, make_user):
    manager = make_user(Role.manager, "orders-page-manager")
    login(manager.username)
    for _ in range(3):
        assert client.post("/api/orders", json=_create_payload()).status_code == 201

    response = client.get("/api/orders?page=1&page_size=2")

    body = response.json()
    assert body["total"] == 3
    assert len(body["items"]) == 2
    assert body["page"] == 1
    assert body["page_size"] == 2


def test_manager_sees_all_orders(client, login, make_user, make_client, db):
    manager = make_user(Role.manager, "all-orders-manager")
    master = make_user(Role.master, "all-orders-master")
    client_row = _client_row(db, "+79990000400")
    device = _device_row(db, client_row)
    _order_row(db, client_row, device, manager.id, "SD-2026-940001")
    _order_row(
        db, client_row, device, manager.id, "SD-2026-940002", master_ids=[master.id]
    )
    login(manager.username)

    assert client.get("/api/orders").json()["total"] == 2

    with make_client() as master_client:
        _login(master_client, master.username)
        assert master_client.get("/api/orders").json()["total"] == 1


def test_master_card_hides_finance(client, login, make_user, make_client, db):
    director = make_user(Role.director, "card-finance-director")
    master = make_user(Role.master, "card-finance-master")
    client_row = _client_row(db, "+79990000500")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        director.id,
        "SD-2026-950001",
        master_ids=[master.id],
        approved_total=Decimal("12500.00"),
    )

    with make_client() as master_client:
        _login(master_client, master.username)
        response = master_client.get(f"/api/orders/{order.id}")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body.get("finance") is None
    assert "purchase_price" not in response.text
    assert "approved_total" not in body


# --- Task 6.1: diagnostics -------------------------------------------------


def test_master_adds_diagnostic_to_assigned_order(client, login, make_user, make_client):
    manager = make_user(Role.manager, "diag-manager")
    master = make_user(Role.master, "diag-master")
    login(manager.username)
    order = client.post("/api/orders", json=_create_payload(master_ids=[master.id])).json()

    with make_client() as master_client:
        _login(master_client, master.username)
        response = _add_diagnostic(master_client, order["id"])

    assert response.status_code == 201, response.text
    assert response.json()["author"]["id"] == master.id


def test_master_cannot_add_to_foreign_order_404(client, login, make_user, make_client):
    manager = make_user(Role.manager, "diag-foreign-manager")
    master = make_user(Role.master, "diag-foreign-master")
    login(manager.username)
    order = client.post("/api/orders", json=_create_payload()).json()

    with make_client() as master_client:
        _login(master_client, master.username)
        response = _add_diagnostic(master_client, order["id"])

    assert response.status_code == 404


def test_diagnostics_are_append_only_no_put_delete_routes(client, login, make_user):
    manager = make_user(Role.manager, "diag-append-manager")
    login(manager.username)
    order = client.post("/api/orders", json=_create_payload()).json()

    for method in ("put", "patch", "delete"):
        response = getattr(client, method)(f"/api/orders/{order['id']}/diagnostics")
        assert response.status_code in (404, 405), (method, response.status_code)


def test_manager_reads_diagnostics(client, login, make_user, make_client):
    director = make_user(Role.director, "diag-read-director")
    manager = make_user(Role.manager, "diag-read-manager")
    login(director.username)
    order = client.post("/api/orders", json=_create_payload()).json()
    assert _add_diagnostic(client, order["id"]).status_code == 201

    with make_client() as manager_client:
        _login(manager_client, manager.username)
        response = manager_client.get(f"/api/orders/{order['id']}/diagnostics")

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1


def test_diagnostic_requires_description(client, login, make_user):
    director = make_user(Role.director, "diag-valid-director")
    login(director.username)
    order = client.post("/api/orders", json=_create_payload()).json()

    response = client.post(f"/api/orders/{order['id']}/diagnostics", json={})

    assert response.status_code == 422


# --- Task 6.2: works --------------------------------------------------------


def _add_work(client, order_id: int, **overrides):
    payload = {
        "title": "Замена экрана",
        "performed_at": datetime.now(UTC).isoformat(),
        "cost": "2500.00",
    }
    payload.update(overrides)
    return client.post(f"/api/orders/{order_id}/works", json=payload)


def test_master_adds_work_with_cost(client, login, make_user, make_client):
    manager = make_user(Role.manager, "work-manager")
    master = make_user(Role.master, "work-master")
    login(manager.username)
    order = client.post("/api/orders", json=_create_payload(master_ids=[master.id])).json()

    with make_client() as master_client:
        _login(master_client, master.username)
        response = _add_work(master_client, order["id"], executor_id=master.id)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["cost"] == "2500.00"
    assert body["executor"]["id"] == master.id


def test_work_cost_must_be_non_negative(client, login, make_user):
    manager = make_user(Role.manager, "work-cost-manager")
    login(manager.username)
    order = client.post("/api/orders", json=_create_payload()).json()

    response = _add_work(client, order["id"], cost="-1.00")

    assert response.status_code == 422


def test_only_author_or_manager_can_edit_work(client, login, make_user, make_client):
    manager = make_user(Role.manager, "work-edit-manager")
    author = make_user(Role.master, "work-edit-author")
    other = make_user(Role.master, "work-edit-other")
    login(manager.username)
    order = client.post(
        "/api/orders", json=_create_payload(master_ids=[author.id, other.id])
    ).json()
    work = client.post(
        f"/api/orders/{order['id']}/works",
        json={
            "title": "Диагностика",
            "executor_id": author.id,
            "performed_at": datetime.now(UTC).isoformat(),
            "cost": "500.00",
        },
    ).json()

    with make_client() as other_client:
        _login(other_client, other.username)
        forbidden = other_client.patch(
            f"/api/works/{work['id']}", json={"title": "Чужая правка"}
        )
    assert forbidden.status_code == 403

    allowed = client.patch(f"/api/works/{work['id']}", json={"cost": "700.00"})
    assert allowed.status_code == 200
    assert allowed.json()["cost"] == "700.00"


def test_work_edit_blocked_after_ready_409(client, login, make_user, db):
    manager = make_user(Role.manager, "work-ready-manager")
    master = make_user(Role.master, "work-ready-master")
    client_row = _client_row(db, "+79990000600")
    device = _device_row(db, client_row)
    order = _order_row(
        db,
        client_row,
        device,
        manager.id,
        "SD-2026-960001",
        status=OrderStatus.in_repair,
        approved_total=Decimal("1000.00"),
    )
    login(manager.username)
    work = client.post(
        f"/api/orders/{order.id}/works",
        json={
            "title": "Ремонт",
            "executor_id": master.id,
            "performed_at": datetime.now(UTC).isoformat(),
            "cost": "1000.00",
        },
    )
    assert work.status_code == 201, work.text

    db.refresh(order)
    order.status = OrderStatus.ready
    db.commit()

    response = client.patch(f"/api/works/{work.json()['id']}", json={"cost": "1200.00"})
    assert response.status_code == 409


def test_works_list_shows_executor(client, login, make_user):
    manager = make_user(Role.manager, "work-list-manager")
    master = make_user(Role.master, "work-list-master")
    login(manager.username)
    order = client.post("/api/orders", json=_create_payload(master_ids=[master.id])).json()
    assert (
        client.post(
            f"/api/orders/{order['id']}/works",
            json={
                "title": "Пайка",
                "executor_id": master.id,
                "performed_at": datetime.now(UTC).isoformat(),
                "cost": "900.00",
            },
        ).status_code
        == 201
    )

    response = client.get(f"/api/orders/{order['id']}/works")

    assert response.status_code == 200
    assert response.json()["items"][0]["executor"]["full_name"] == master.full_name


def test_manager_sees_works_of_all_masters(client, login, make_user):
    manager = make_user(Role.manager, "work-all-manager")
    first = make_user(Role.master, "work-all-first")
    second = make_user(Role.master, "work-all-second")
    login(manager.username)
    order = client.post(
        "/api/orders", json=_create_payload(master_ids=[first.id, second.id])
    ).json()

    for master in (first, second):
        assert (
            client.post(
                f"/api/orders/{order['id']}/works",
                json={
                    "title": f"Работа {master.username}",
                    "executor_id": master.id,
                    "performed_at": datetime.now(UTC).isoformat(),
                    "cost": "100.00",
                },
            ).status_code
            == 201
        )

    response = client.get(f"/api/orders/{order['id']}/works")

    assert len(response.json()["items"]) == 2
