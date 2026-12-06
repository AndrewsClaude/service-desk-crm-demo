from datetime import datetime, UTC

from app.db.enums import (
    DeviceType,
    OrderPartStatus,
    OrderStatus,
    PaymentMethod,
    Role,
)
from app.db.models.client import Client
from app.db.models.device import Device
from app.db.models.order import RepairOrder
from app.db.models.order_assignment import OrderAssignment
from app.db.models.order_part import OrderPart
from app.db.models.part import Part
from app.db.models.payment import Payment
from app.db.models.repair_work import RepairWork
from app.db.models.user import User

TEST_PASSWORD = "Password123!"


def _login(client, username: str) -> None:
    response = client.post(
        "/api/auth/login", json={"username": username, "password": TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text


def _order(
    db,
    author_id: int,
    number: str = "SD-2026-400001",
    status: OrderStatus = OrderStatus.accepted,
    problem: str = "Разбит экран",
    master_id: int | None = None,
    approved_total: str | None = None,
) -> RepairOrder:
    client_row = Client(full_name="Клиент Документов", phone="+79993330001")
    db.add(client_row)
    db.flush()
    device = Device(
        client_id=client_row.id,
        type=DeviceType.smartphone,
        brand="Samsung",
        model="Galaxy S23",
    )
    db.add(device)
    db.flush()
    order = RepairOrder(
        number=number,
        client_id=client_row.id,
        device_id=device.id,
        reported_problem=problem,
        created_by=author_id,
        status=status,
        approved_total=approved_total,
        accessories="Чехол, зарядка",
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


def _work(db, order_id: int, executor_id: int, title: str, cost: str):
    row = RepairWork(
        order_id=order_id,
        title=title,
        executor_id=executor_id,
        performed_at=datetime.now(UTC),
        cost=cost,
    )
    db.add(row)
    db.commit()


def _part(db, order_id, user_id, name: str, price: str, qty: int):
    part = Part(
        name=name,
        sku=f"DOC-{name}-{qty}",
        category="Детали",
        unit="шт",
        purchase_price="100.00",
        sale_price=price,
        quantity_on_hand=10,
    )
    db.add(part)
    db.flush()
    db.add(
        OrderPart(
            order_id=order_id,
            part_id=part.id,
            quantity=qty,
            unit_sale_price=price,
            unit_purchase_price="100.00",
            status=OrderPartStatus.approved,
            requested_by=user_id,
            decided_by=user_id,
            decided_at=datetime.now(UTC),
        )
    )
    db.commit()


def test_receipt_contains_number_client_device_problem(client, login, make_user, db):
    director = make_user(Role.director, "doc-receipt")
    order = _order(db, director.id)
    login(director.username)

    response = client.get(f"/api/orders/{order.id}/documents/receipt")

    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "text/html; charset=utf-8"
    html = response.text
    assert order.number in html
    assert "Клиент Документов" in html
    assert "Samsung Galaxy S23" in html
    assert "Разбит экран" in html
    assert "Чехол, зарядка" in html
    assert "@page" in html


def test_act_contains_works_parts_and_totals(client, login, make_user, db):
    director = make_user(Role.director, "doc-act")
    order = _order(
        db, director.id, status=OrderStatus.ready, approved_total="8500.00"
    )
    for index in range(4):
        _work(db, order.id, director.id, f"Работа {index}", "1000.00")
    for index in range(4):
        _part(db, order.id, director.id, f"Деталь{index}", "500.00", 1)
    db.add(
        Payment(
            order_id=order.id,
            amount="8500.00",
            method=PaymentMethod.cash,
            paid_at=datetime.now(UTC),
            created_by=director.id,
        )
    )
    db.commit()
    login(director.username)

    response = client.get(f"/api/orders/{order.id}/documents/act")

    assert response.status_code == 200, response.text
    html = response.text
    assert "Работа 3" in html
    assert "Деталь3" in html
    assert "8" in html and "500" in html
    assert "Оплачено" in html
    assert "Остаток" in html


def test_receipt_escapes_html(client, login, make_user, db):
    director = make_user(Role.director, "doc-escape")
    order = _order(db, director.id, problem="<script>alert('x')</script>")
    login(director.username)

    html = client.get(f"/api/orders/{order.id}/documents/receipt").text

    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_receipt_is_unavailable_before_acceptance(client, login, make_user, db):
    director = make_user(Role.director, "doc-receipt-new")
    order = _order(db, director.id, status=OrderStatus.new)
    login(director.username)

    response = client.get(f"/api/orders/{order.id}/documents/receipt")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "receipt_not_available"


def test_master_receipt_only_for_assigned(client, login, make_user, db):
    director = make_user(Role.director, "doc-master-director")
    master = make_user(Role.master, "doc-master")
    own = _order(db, director.id, master_id=master.id, number="SD-2026-400002")
    foreign = _order(db, director.id, number="SD-2026-400003")
    login(master.username)

    assert client.get(f"/api/orders/{own.id}/documents/receipt").status_code == 200
    assert client.get(f"/api/orders/{foreign.id}/documents/receipt").status_code == 404


def test_act_requires_manager_or_director(client, login, make_user, db):
    director = make_user(Role.director, "doc-act-master-director")
    master = make_user(Role.master, "doc-act-master")
    order = _order(
        db,
        director.id,
        status=OrderStatus.ready,
        master_id=master.id,
        approved_total="1000.00",
    )
    login(master.username)

    response = client.get(f"/api/orders/{order.id}/documents/act")

    assert response.status_code == 403


def test_document_renders_with_cyrillic_and_long_text(client, login, make_user, db):
    director = make_user(Role.director, "doc-long")
    problem = "Ж" * 500
    order = _order(db, director.id, problem=problem)
    login(director.username)

    html = client.get(f"/api/orders/{order.id}/documents/receipt").text

    assert problem in html
    assert "ServiceDesk CRM" in html
