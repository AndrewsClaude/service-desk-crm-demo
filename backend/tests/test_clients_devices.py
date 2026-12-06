from app.db.enums import DeviceType, OrderStatus, Role
from app.db.models.client import Client
from app.db.models.device import Device
from app.db.models.order import RepairOrder
from app.db.models.order_assignment import OrderAssignment

TEST_PASSWORD = "Password123!"


def _login(client, username: str) -> None:
    response = client.post(
        "/api/auth/login", json={"username": username, "password": TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text


def _client_row(db, phone: str = "+79990000000", name: str = "Клиент Тестовый") -> Client:
    record = Client(full_name=name, phone=phone)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def _device_row(db, client_row: Client, serial: str | None = None) -> Device:
    device = Device(
        client_id=client_row.id,
        type=DeviceType.laptop,
        brand="Lenovo",
        model="ThinkPad T14",
        serial_number=serial,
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
    master_id: int | None = None,
    status: OrderStatus = OrderStatus.new,
) -> RepairOrder:
    order = RepairOrder(
        number=number,
        client_id=client_row.id,
        device_id=device.id,
        reported_problem="Не включается",
        created_by=author_id,
        status=status,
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


def test_create_client_normalizes_phone(client, login, make_user):
    director = make_user(Role.director, "clients-director")
    login(director.username)

    response = client.post(
        "/api/clients",
        json={"full_name": "Иван Петров", "phone": "+7 (999) 123-45-67"},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["phone"] == "+79991234567"
    assert body["orders_count"] == 0


def test_duplicate_phone_returns_warning_but_creates(client, login, make_user):
    director = make_user(Role.director, "duplicate-director")
    login(director.username)

    first = client.post(
        "/api/clients", json={"full_name": "Первый", "phone": "+7 999 111-22-33"}
    )
    assert first.status_code == 201

    check = client.get("/api/clients/check-duplicate?phone=89991112233")
    assert check.status_code == 200
    assert check.json()["duplicate"] is True
    assert check.json()["clients"][0]["id"] == first.json()["id"]

    second = client.post(
        "/api/clients", json={"full_name": "Второй", "phone": "89991112233"}
    )
    assert second.status_code == 201, second.text
    assert second.json()["phone"] == "+79991112233"


def test_list_clients_search_by_phone_digits(client, login, make_user, db):
    director = make_user(Role.director, "search-director")
    _client_row(db, phone="+79991234567", name="Мария Соколова")
    login(director.username)

    response = client.get("/api/clients?search=999123")

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["full_name"] == "Мария Соколова"


def test_client_card_counts_orders(client, login, make_user, db):
    director = make_user(Role.director, "card-director")
    client_row = _client_row(db, phone="+79995550000", name="Пётр Иванов")
    device = _device_row(db, client_row)
    _order_row(db, client_row, device, director.id, "SD-2026-900001")
    login(director.username)

    response = client.get(f"/api/clients/{client_row.id}")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["orders_count"] == 1
    assert body["devices"][0]["id"] == device.id
    assert body["orders"][0]["number"] == "SD-2026-900001"


def test_manager_updates_client(client, login, make_user, db):
    manager = make_user(Role.manager, "update-manager")
    client_row = _client_row(db, phone="+79993334444", name="Старое Имя")
    login(manager.username)

    response = client.patch(
        f"/api/clients/{client_row.id}",
        json={"full_name": "Новое Имя", "phone": "+7 (999) 333-44-44", "note": "VIP"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["full_name"] == "Новое Имя"
    assert response.json()["phone"] == "+79993334444"
    assert response.json()["note"] == "VIP"


def test_master_cannot_list_clients_403(client, login, make_user):
    master = make_user(Role.master, "clients-master")
    login(master.username)

    response = client.get("/api/clients")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_client_not_found_404(client, login, make_user):
    manager = make_user(Role.manager, "missing-manager")
    login(manager.username)

    response = client.get("/api/clients/999999")

    assert response.status_code == 404


def test_create_device_for_client(client, login, make_user, db):
    manager = make_user(Role.manager, "device-manager")
    client_row = _client_row(db, phone="+79991110000")
    login(manager.username)

    response = client.post(
        "/api/devices",
        json={
            "client_id": client_row.id,
            "type": "laptop",
            "brand": "Apple",
            "model": "MacBook Air",
            "serial_number": "C02ABC123",
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["type"] == "laptop"
    assert body["client_id"] == client_row.id


def test_device_type_validated(client, login, make_user, db):
    manager = make_user(Role.manager, "device-type-manager")
    client_row = _client_row(db, phone="+79992220000")
    login(manager.username)

    response = client.post(
        "/api/devices",
        json={"client_id": client_row.id, "type": "tv", "brand": "Sony", "model": "Bravia"},
    )

    assert response.status_code == 422


def test_device_card_lists_orders(client, login, make_user, db):
    director = make_user(Role.director, "device-card-director")
    client_row = _client_row(db, phone="+79993330000", name="Владелец Устройства")
    device = _device_row(db, client_row)
    _order_row(db, client_row, device, director.id, "SD-2026-900002")
    login(director.username)

    response = client.get(f"/api/devices/{device.id}")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["client"]["id"] == client_row.id
    assert [item["number"] for item in body["orders"]] == ["SD-2026-900002"]


def test_cannot_move_device_to_other_client(client, login, make_user, db):
    manager = make_user(Role.manager, "device-owner-manager")
    first = _client_row(db, phone="+79994440000", name="Первый Клиент")
    second = _client_row(db, phone="+79994440001", name="Второй Клиент")
    device = _device_row(db, first)
    login(manager.username)

    moved = client.patch(f"/api/devices/{device.id}", json={"client_id": second.id})

    assert moved.status_code == 409
    assert moved.json()["error"]["code"] == "device_owner_immutable"

    renamed = client.patch(f"/api/devices/{device.id}", json={"model": "ThinkPad P1"})
    assert renamed.status_code == 200
    assert renamed.json()["model"] == "ThinkPad P1"


def test_master_sees_device_of_assigned_order_only(client, login, make_user, make_client, db):
    director = make_user(Role.director, "device-access-director")
    master = make_user(Role.master, "device-access-master")
    first = _client_row(db, phone="+79995550001", name="Свой Клиент")
    second = _client_row(db, phone="+79995550002", name="Чужой Клиент")
    own_device = _device_row(db, first, serial="OWN-1")
    foreign_device = _device_row(db, second, serial="FOREIGN-1")
    _order_row(db, first, own_device, director.id, "SD-2026-900003", master_id=master.id)

    with make_client() as master_client:
        _login(master_client, master.username)

        own = master_client.get(f"/api/devices/{own_device.id}")
        assert own.status_code == 200, own.text

        foreign = master_client.get(f"/api/devices/{foreign_device.id}")
        assert foreign.status_code == 404

        assert master_client.get("/api/devices").status_code == 403


def test_master_client_card_hides_other_orders_and_devices(
    client, make_user, make_client, db
):
    director = make_user(Role.director, "client-scope-director")
    master = make_user(Role.master, "client-scope-master")
    client_row = _client_row(db, phone="+79995550010", name="Общий Клиент")
    own_device = _device_row(db, client_row, serial="OWN-2")
    other_device = _device_row(db, client_row, serial="OTHER-2")
    own_order = _order_row(
        db,
        client_row,
        own_device,
        director.id,
        "SD-2026-900010",
        master_id=master.id,
    )
    _order_row(
        db, client_row, other_device, director.id, "SD-2026-900011"
    )

    with make_client() as master_client:
        _login(master_client, master.username)
        response = master_client.get(f"/api/clients/{client_row.id}")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["orders_count"] == 1
    assert [device["id"] for device in body["devices"]] == [own_device.id]
    assert [order["id"] for order in body["orders"]] == [own_order.id]


def test_master_device_card_hides_other_orders(
    client, make_user, make_client, db
):
    director = make_user(Role.director, "device-scope-director")
    master = make_user(Role.master, "device-scope-master")
    client_row = _client_row(db, phone="+79995550012", name="Владелец Ноутбука")
    device = _device_row(db, client_row, serial="SHARED-1")
    own_order = _order_row(
        db,
        client_row,
        device,
        director.id,
        "SD-2026-900012",
        master_id=master.id,
    )
    _order_row(db, client_row, device, director.id, "SD-2026-900013")

    with make_client() as master_client:
        _login(master_client, master.username)
        response = master_client.get(f"/api/devices/{device.id}")

    assert response.status_code == 200, response.text
    assert [order["id"] for order in response.json()["orders"]] == [own_order.id]
