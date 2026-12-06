from app.db.enums import Role
from app.db.models.part import Part

TEST_PASSWORD = "Password123!"


def _login(client, username: str) -> None:
    response = client.post(
        "/api/auth/login", json={"username": username, "password": TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text


def _part_row(
    db,
    sku: str = "SKU-1",
    name: str = "Экран iPhone 13",
    quantity: int = 0,
    category: str = "Дисплеи",
) -> Part:
    part = Part(
        name=name,
        sku=sku,
        category=category,
        unit="шт",
        quantity_on_hand=quantity,
        min_quantity=1,
        purchase_price="1000.00",
        sale_price="2000.00",
    )
    db.add(part)
    db.commit()
    db.refresh(part)
    return part


def test_director_creates_part_with_prices(client, login, make_user):
    director = make_user(Role.director, "inventory-director")
    login(director.username)

    response = client.post(
        "/api/parts",
        json={
            "name": "Экран iPhone 13",
            "sku": "SCR-IP13",
            "category": "Дисплеи",
            "unit": "шт",
            "purchase_price": "4500.00",
            "sale_price": "6500.00",
            "min_quantity": 2,
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["sku"] == "SCR-IP13"
    assert body["quantity_on_hand"] == 0
    assert body["purchase_price"] == "4500.00"


def test_manager_cannot_create_part_403(client, login, make_user):
    manager = make_user(Role.manager, "inventory-manager")
    login(manager.username)

    response = client.post(
        "/api/parts",
        json={
            "name": "Экран",
            "sku": "SCR-1",
            "category": "Дисплеи",
            "unit": "шт",
            "purchase_price": "1.00",
            "sale_price": "2.00",
        },
    )

    assert response.status_code == 403


def test_manager_list_includes_purchase_price(client, login, make_user, db):
    manager = make_user(Role.manager, "inventory-manager-list")
    _part_row(db, sku="SKU-MANAGER")
    login(manager.username)

    response = client.get("/api/parts")

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["purchase_price"] == "1000.00"


def test_master_list_hides_purchase_price(client, login, make_user, db):
    master = make_user(Role.master, "inventory-master")
    _part_row(db, sku="SKU-MASTER")
    login(master.username)

    response = client.get("/api/parts")

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert "purchase_price" not in item


def test_deactivate_part_keeps_history(client, login, make_user, db):
    director = make_user(Role.director, "inventory-deactivate")
    part = _part_row(db, sku="SKU-OFF")
    login(director.username)

    response = client.post(f"/api/parts/{part.id}/deactivate")
    assert response.status_code == 200, response.text
    assert response.json()["is_active"] is False

    rows = client.get("/api/parts?is_active=false").json()["items"]
    assert [row["id"] for row in rows] == [part.id]


def test_sku_unique_409(client, login, make_user):
    director = make_user(Role.director, "inventory-sku")
    login(director.username)
    payload = {
        "name": "Экран",
        "sku": "DUP-1",
        "category": "Дисплеи",
        "unit": "шт",
        "purchase_price": "1.00",
        "sale_price": "2.00",
    }
    assert client.post("/api/parts", json=payload).status_code == 201

    response = client.post("/api/parts", json={**payload, "name": "Другой экран"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "sku_taken"


def test_negative_price_422(client, login, make_user):
    director = make_user(Role.director, "inventory-negative")
    login(director.username)

    response = client.post(
        "/api/parts",
        json={
            "name": "Экран",
            "sku": "NEG-1",
            "category": "Дисплеи",
            "unit": "шт",
            "purchase_price": "-1.00",
            "sale_price": "2.00",
        },
    )

    assert response.status_code == 422


def _receipt(
    client,
    part_id: int,
    key: str = "receipt-key-1",
    quantity: int = 5,
    unit_purchase_price: str = "900.00",
):
    return client.post(
        "/api/stock/receipts",
        headers={"Idempotency-Key": key},
        json={
            "part_id": part_id,
            "quantity": quantity,
            "unit_purchase_price": unit_purchase_price,
        },
    )


def test_receipt_increases_stock_and_writes_movement(client, login, make_user, db):
    director = make_user(Role.director, "stock-receipt")
    part = _part_row(db, sku="SKU-RECEIPT")
    login(director.username)

    response = _receipt(client, part.id, quantity=5)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["movement"]["type"] == "receipt"
    assert body["movement"]["quantity_delta"] == 5
    assert body["part"]["quantity_on_hand"] == 5


def test_receipt_zero_quantity_422(client, login, make_user, db):
    director = make_user(Role.director, "stock-zero")
    part = _part_row(db, sku="SKU-ZERO")
    login(director.username)

    response = _receipt(client, part.id, quantity=0)

    assert response.status_code == 422


def test_receipt_with_same_idempotency_key_creates_one_movement(
    client, login, make_user, db
):
    director = make_user(Role.director, "stock-idempotent")
    part = _part_row(db, sku="SKU-IDEM")
    login(director.username)

    first = _receipt(client, part.id, key="same-key")
    second = _receipt(client, part.id, key="same-key")

    assert first.status_code == 201, first.text
    assert second.status_code == 200, second.text
    assert first.json()["movement"]["id"] == second.json()["movement"]["id"]
    movements = client.get(f"/api/stock/movements?part_id={part.id}").json()
    assert movements["total"] == 1
    assert movements["items"][0]["quantity_delta"] == 5


def test_receipt_without_key_400(client, login, make_user, db):
    director = make_user(Role.director, "stock-no-key")
    part = _part_row(db, sku="SKU-NOKEY")
    login(director.username)

    response = client.post(
        "/api/stock/receipts",
        json={
            "part_id": part.id,
            "quantity": 2,
            "unit_purchase_price": "10.00",
        },
    )

    assert response.status_code == 400


def test_movements_filtered_by_part(client, login, make_user, db):
    director = make_user(Role.director, "stock-filter")
    first = _part_row(db, sku="SKU-FILTER-1")
    second = _part_row(db, sku="SKU-FILTER-2")
    login(director.username)
    _receipt(client, first.id, key="filter-1")
    _receipt(client, second.id, key="filter-2")

    response = client.get(f"/api/stock/movements?part_id={second.id}")

    assert response.status_code == 200
    rows = response.json()["items"]
    assert len(rows) == 1
    assert rows[0]["part_id"] == second.id


def test_stock_equals_sum_of_movements(client, login, make_user, db):
    director = make_user(Role.director, "stock-sum")
    part = _part_row(db, sku="SKU-SUM")
    login(director.username)
    _receipt(client, part.id, key="sum-1", quantity=10)
    _receipt(client, part.id, key="sum-2", quantity=4)

    part_response = client.get(f"/api/parts?q={part.sku}").json()["items"][0]
    movements = client.get(f"/api/stock/movements?part_id={part.id}").json()["items"]
    assert part_response["quantity_on_hand"] == 14
    assert sum(row["quantity_delta"] for row in movements) == 14

import threading
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import func, select

from app.db.enums import DeviceType, OrderPartStatus, OrderStatus, StockMovementType
from app.db.models.client import Client
from app.db.models.device import Device
from app.db.models.order import RepairOrder
from app.db.models.order_assignment import OrderAssignment
from app.db.models.order_part import OrderPart
from app.db.models.stock_movement import StockMovement


def _order_for_parts(db, author_id: int, number: str, phone: str) -> RepairOrder:
    client_row = Client(full_name="Клиент Склад", phone=phone)
    db.add(client_row)
    db.flush()
    device = Device(
        client_id=client_row.id,
        type=DeviceType.smartphone,
        brand="Apple",
        model="iPhone 13",
    )
    db.add(device)
    db.flush()
    order = RepairOrder(
        number=number,
        client_id=client_row.id,
        device_id=device.id,
        reported_problem="Не работает экран",
        created_by=author_id,
        status=OrderStatus.diagnostics,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def _request_part(client, order_id: int, part_id: int, quantity: int = 1):
    return client.post(
        f"/api/orders/{order_id}/parts",
        json={"part_id": part_id, "quantity": quantity},
    )


def test_request_part_does_not_change_stock(client, login, make_user, db):
    director = make_user(Role.director, "part-request-director")
    part = _part_row(db, sku="SKU-REQUEST", quantity=2)
    order = _order_for_parts(db, director.id, "SD-2026-800001", "+79990008001")
    login(director.username)

    response = _request_part(client, order.id, part.id, quantity=1)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "pending"
    assert body["part"]["id"] == part.id
    assert body["unit_sale_price"] == "2000.00"
    stock = client.get(f"/api/parts?q={part.sku}").json()["items"][0]
    assert stock["quantity_on_hand"] == 2


def test_manager_approve_decreases_stock_and_creates_movement(
    client, login, make_user, db
):
    director = make_user(Role.director, "part-approve-director")
    manager = make_user(Role.manager, "part-approve-manager")
    part = _part_row(db, sku="SKU-APPROVE", quantity=3)
    order = _order_for_parts(db, director.id, "SD-2026-800002", "+79990008002")
    login(director.username)
    order_part_id = _request_part(client, order.id, part.id, 2).json()["id"]
    login(manager.username)

    response = client.post(f"/api/orders/{order.id}/parts/{order_part_id}/approve")

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "approved"
    stock = client.get(f"/api/parts?q={part.sku}").json()["items"][0]
    assert stock["quantity_on_hand"] == 1
    movements = client.get(f"/api/stock/movements?order_id={order.id}").json()["items"]
    assert len(movements) == 1
    assert movements[0]["type"] == "write_off"
    assert movements[0]["quantity_delta"] == -2
    assert movements[0]["order_part_id"] == order_part_id


def test_master_cannot_approve_403(client, login, make_user, db):
    director = make_user(Role.director, "part-master-director")
    master = make_user(Role.master, "part-master")
    part = _part_row(db, sku="SKU-MASTER-APPROVE", quantity=1)
    order = _order_for_parts(db, director.id, "SD-2026-800003", "+79990008003")
    login(director.username)
    order_part_id = _request_part(client, order.id, part.id, 1).json()["id"]
    login(master.username)

    response = client.post(f"/api/orders/{order.id}/parts/{order_part_id}/approve")

    assert response.status_code == 403


def test_insufficient_stock_409_and_stock_unchanged(client, login, make_user, db):
    director = make_user(Role.director, "part-insufficient")
    part = _part_row(db, sku="SKU-INSUFFICIENT", quantity=1)
    order = _order_for_parts(db, director.id, "SD-2026-800004", "+79990008004")
    login(director.username)
    order_part_id = _request_part(client, order.id, part.id, 2).json()["id"]

    response = client.post(f"/api/orders/{order.id}/parts/{order_part_id}/approve")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "insufficient_stock"
    stock = client.get(f"/api/parts?q={part.sku}").json()["items"][0]
    assert stock["quantity_on_hand"] == 1


def test_approve_twice_409_stock_changed_once(client, login, make_user, db):
    director = make_user(Role.director, "part-twice")
    part = _part_row(db, sku="SKU-TWICE", quantity=2)
    order = _order_for_parts(db, director.id, "SD-2026-800005", "+79990008005")
    login(director.username)
    order_part_id = _request_part(client, order.id, part.id, 1).json()["id"]

    first = client.post(f"/api/orders/{order.id}/parts/{order_part_id}/approve")
    second = client.post(f"/api/orders/{order.id}/parts/{order_part_id}/approve")

    assert first.status_code == 200
    assert second.status_code == 409
    stock = client.get(f"/api/parts?q={part.sku}").json()["items"][0]
    assert stock["quantity_on_hand"] == 1
    movements = client.get(f"/api/stock/movements?order_id={order.id}").json()
    assert movements["total"] == 1


def test_duplicate_pending_request_409(client, login, make_user, db):
    director = make_user(Role.director, "part-duplicate")
    part = _part_row(db, sku="SKU-DUP-PART", quantity=2)
    order = _order_for_parts(db, director.id, "SD-2026-800006", "+79990008006")
    login(director.username)
    assert _request_part(client, order.id, part.id, 1).status_code == 201

    response = _request_part(client, order.id, part.id, 1)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "duplicate_active_part"


def _parallel_approve(make_client, username, order_id, opid, count):
    barrier = threading.Barrier(count)
    results = []

    def worker():
        with make_client() as thread_client:
            _login(thread_client, username)
            barrier.wait()
            response = thread_client.post(
                f"/api/orders/{order_id}/parts/{opid}/approve"
            )
            results.append(response.status_code)

    with ThreadPoolExecutor(max_workers=count) as pool:
        futures = [pool.submit(worker) for _ in range(count)]
        for future in futures:
            future.result()
    return results


def test_concurrent_approvals_write_off_once(
    client, login, make_user, db, make_client
):
    director = make_user(Role.director, "part-race-director")
    manager = make_user(Role.manager, "part-race-manager")
    part = _part_row(db, sku="SKU-RACE", quantity=1)
    order = _order_for_parts(db, director.id, "SD-2026-800007", "+79990008007")
    login(director.username)
    opid = _request_part(client, order.id, part.id, 1).json()["id"]

    results = _parallel_approve(make_client, manager.username, order.id, opid, 5)

    assert results.count(200) == 1
    assert results.count(409) == 4
    movements = client.get(f"/api/stock/movements?order_id={order.id}").json()
    assert movements["total"] == 1
    stock = client.get(f"/api/parts?q={part.sku}").json()["items"][0]
    assert stock["quantity_on_hand"] == 0



def test_two_orders_compete_for_last_unit_one_fails(
    client, login, make_user, db, make_client
):
    director = make_user(Role.director, "part-last-director")
    manager = make_user(Role.manager, "part-last-manager")
    part = _part_row(db, sku="SKU-LAST", quantity=1)
    first = _order_for_parts(db, director.id, "SD-2026-800008", "+79990008008")
    second = _order_for_parts(db, director.id, "SD-2026-800009", "+79990008009")
    login(director.username)
    first_op = _request_part(client, first.id, part.id, 1).json()["id"]
    second_op = _request_part(client, second.id, part.id, 1).json()["id"]

    barrier = threading.Barrier(2)
    results = []

    def worker(order_id: int, opid: int):
        with make_client() as thread_client:
            _login(thread_client, manager.username)
            barrier.wait()
            response = thread_client.post(
                f"/api/orders/{order_id}/parts/{opid}/approve"
            )
            results.append(response.status_code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(worker, first.id, first_op),
            pool.submit(worker, second.id, second_op),
        ]
        for future in futures:
            future.result()

    assert sorted(results) == [200, 409]
    stock = client.get(f"/api/parts?q={part.sku}").json()["items"][0]
    assert stock["quantity_on_hand"] == 0


def test_stock_never_negative_after_stress(
    client, login, make_user, db, make_client
):
    director = make_user(Role.director, "part-stress-director")
    manager = make_user(Role.manager, "part-stress-manager")
    part = _part_row(db, sku="SKU-STRESS", quantity=3)
    locations = []
    login(director.username)
    for index in range(10):
        order = _order_for_parts(
            db, director.id, f"SD-2026-8100{index:02d}", f"+7999010{index:04d}"
        )
        opid = _request_part(client, order.id, part.id, 1).json()["id"]
        locations.append((order.id, opid))

    barrier = threading.Barrier(10)
    results = []

    def worker(order_id: int, opid: int):
        with make_client() as thread_client:
            _login(thread_client, manager.username)
            barrier.wait()
            response = thread_client.post(
                f"/api/orders/{order_id}/parts/{opid}/approve"
            )
            results.append(response.status_code)

    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = [pool.submit(worker, order_id, opid) for order_id, opid in locations]
        for future in futures:
            future.result()

    assert results.count(200) == 3
    assert results.count(409) == 7
    stock = client.get(f"/api/parts?q={part.sku}").json()["items"][0]
    assert stock["quantity_on_hand"] == 0
    movements = client.get(f"/api/stock/movements?part_id={part.id}").json()["items"]
    assert sum(row["quantity_delta"] for row in movements) == -3


def test_master_cannot_cancel_part_of_foreign_order(
    client, login, make_user, db
):
    director = make_user(Role.director, "part-cancel-director")
    first_master = make_user(Role.master, "part-cancel-first")
    second_master = make_user(Role.master, "part-cancel-second")
    part = _part_row(db, sku="SKU-CANCEL-FOREIGN", quantity=2)
    order = _order_for_parts(
        db, director.id, "SD-2026-800010", "+79990008010"
    )
    db.add(
        OrderAssignment(
            order_id=order.id,
            master_id=first_master.id,
            assigned_by=director.id,
        )
    )
    db.commit()

    login(first_master.username)
    requested = _request_part(client, order.id, part.id, 1)
    assert requested.status_code == 201, requested.text
    order_part_id = requested.json()["id"]

    login(second_master.username)
    response = client.post(
        f"/api/orders/{order.id}/parts/{order_part_id}/cancel"
    )

    assert response.status_code == 404
    db.expire_all()
    assert db.get(OrderPart, order_part_id).status == OrderPartStatus.pending


def test_master_movements_hide_purchase_price(
    client, login, make_user, db
):
    director = make_user(Role.director, "movement-price-director")
    master = make_user(Role.master, "movement-price-master")
    part = _part_row(db, sku="SKU-MOVEMENT-PRICE", quantity=3)
    order = _order_for_parts(
        db, director.id, "SD-2026-800011", "+79990008011"
    )
    db.add(
        OrderAssignment(
            order_id=order.id,
            master_id=master.id,
            assigned_by=director.id,
        )
    )
    db.add(
        StockMovement(
            part_id=part.id,
            type=StockMovementType.write_off,
            quantity_delta=-1,
            unit_purchase_price="500.00",
            unit_sale_price="900.00",
            order_id=order.id,
            user_id=director.id,
        )
    )
    db.commit()

    login(master.username)
    response = client.get(f"/api/stock/movements?order_id={order.id}")

    assert response.status_code == 200, response.text
    item = response.json()["items"][0]
    assert "unit_purchase_price" not in item

    login(director.username)
    response = client.get(f"/api/stock/movements?order_id={order.id}")
    assert response.json()["items"][0]["unit_purchase_price"] == "500.00"
