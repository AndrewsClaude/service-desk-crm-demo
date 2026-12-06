from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.db.enums import (
    DeviceType,
    EstimateStatus,
    OrderPartStatus,
    OrderStatus,
    PaymentMethod,
    StockMovementType,
)
from app.db.models.audit_log import AuditLog
from app.db.models.client import Client
from app.db.models.cost_estimate import CostEstimate
from app.db.models.device import Device
from app.db.models.diagnostic import Diagnostic
from app.db.models.order import RepairOrder
from app.db.models.order_assignment import OrderAssignment
from app.db.models.order_part import OrderPart
from app.db.models.order_status_history import OrderStatusHistory
from app.db.models.part import Part
from app.db.models.payment import Payment
from app.db.models.refund import Refund
from app.db.models.repair_work import RepairWork
from app.db.models.stock_movement import StockMovement
from app.db.models.user import User
from app.modules.audit import service as audit
from app.modules.seed.seed_users import ensure_users

SEED_VERSION = 1

CLIENTS = (
    ("Михаил Орлов", "+79005550001", "m.orlov@example.ru"),
    ("Екатерина Белова", "+79005550002", "e.belova@example.ru"),
    ("Илья Новиков", "+79005550003", "i.novikov@example.ru"),
    ("Марина Ковалёва", "+79005550004", "m.kovaleva@example.ru"),
    ("Павел Фролов", "+79005550005", "p.frolov@example.ru"),
    ("Софья Захарова", "+79005550006", "s.zakharova@example.ru"),
    ("Никита Егоров", "+79005550007", "n.egorov@example.ru"),
    ("Алина Соловьёва", "+79005550008", "a.soloveva@example.ru"),
    ("Роман Гусев", "+79005550009", "r.gusev@example.ru"),
    ("Вера Титова", "+79005550010", "v.titova@example.ru"),
    ("Максим Павлов", "+79005550011", "m.pavlov@example.ru"),
    ("Дарья Крылова", "+79005550012", "d.krylova@example.ru"),
)

DEVICES = (
    (0, DeviceType.smartphone, "Apple", "iPhone 13", "DEMO-IP13-001"),
    (1, DeviceType.laptop, "Lenovo", "IdeaPad 5", "DEMO-LN5-001"),
    (2, DeviceType.tablet, "Samsung", "Galaxy Tab S8", "DEMO-TAB-001"),
    (3, DeviceType.desktop, "HP", "ProDesk 400", "DEMO-PC-001"),
    (4, DeviceType.smartphone, "Samsung", "Galaxy S23", "DEMO-S23-001"),
    (5, DeviceType.smartphone, "Xiaomi", "Redmi Note 12", "DEMO-RN12-001"),
    (6, DeviceType.laptop, "Apple", "MacBook Air M2", "DEMO-MBA-001"),
    (7, DeviceType.laptop, "Asus", "ZenBook 14", "DEMO-ZB14-001"),
    (8, DeviceType.tablet, "Apple", "iPad Air", "DEMO-IPAD-001"),
    (9, DeviceType.tablet, "Huawei", "MatePad 11", "DEMO-MP11-001"),
    (10, DeviceType.desktop, "Dell", "OptiPlex 7090", "DEMO-DELL-001"),
    (11, DeviceType.desktop, "Acer", "Aspire TC", "DEMO-ACER-001"),
    (0, DeviceType.smartphone, "Google", "Pixel 7", "DEMO-PIX7-001"),
    (1, DeviceType.laptop, "Acer", "Swift 3", "DEMO-SW3-001"),
    (4, DeviceType.tablet, "Lenovo", "Tab P11", "DEMO-TABP11-001"),
)

PARTS = (
    ("DEMO-DISPLAY-12", "Дисплей iPhone 12", "Экраны", "шт", 800, 1000, 3, 10),
    ("DEMO-BATTERY-12", "Аккумулятор iPhone 12", "Питание", "шт", 700, 1200, 3, 10),
    ("DEMO-CONNECTOR-12", "Разъём зарядки iPhone 12", "Разъёмы", "шт", 800, 1300, 3, 10),
    ("DEMO-SSD-512", "SSD 512 ГБ", "Накопители", "шт", 3500, 5200, 2, 10),
    ("DEMO-RAM-8", "Память DDR4 8 ГБ", "Память", "шт", 1500, 2400, 2, 10),
    ("DEMO-KEYBOARD", "Клавиатура ноутбука", "Ввод", "шт", 1200, 2000, 1, 10),
    ("DEMO-FAN", "Кулер ноутбука", "Охлаждение", "шт", 900, 1600, 2, 10),
    ("DEMO-TAB-GLASS", "Стекло планшета", "Стёкла", "шт", 1100, 1900, 1, 10),
    ("DEMO-BATTERY-TAB", "Аккумулятор планшета", "Питание", "шт", 1400, 2300, 2, 10),
    ("DEMO-POWER", "Блок питания 500 Вт", "Питание", "шт", 2200, 3500, 1, 2),
)


def _marker(db: Session) -> bool:
    return (
        db.scalar(
            select(AuditLog.id).where(
                AuditLog.action == "seed.version",
                AuditLog.entity_type == "seed",
                AuditLog.summary == f"seed_version={SEED_VERSION}",
            )
        )
        is not None
    )


def _client(db: Session, full_name: str, phone: str, email: str) -> tuple[Client, bool]:
    client = db.scalar(select(Client).where(Client.phone == phone))
    if client is not None:
        return client, False
    client = Client(full_name=full_name, phone=phone, email=email)
    db.add(client)
    db.flush()
    return client, True


def _device(
    db: Session,
    client: Client,
    device_type: DeviceType,
    brand: str,
    model: str,
    serial: str,
) -> tuple[Device, bool]:
    device = db.scalar(select(Device).where(Device.serial_number == serial))
    if device is not None:
        return device, False
    device = Device(
        client_id=client.id,
        type=device_type,
        brand=brand,
        model=model,
        serial_number=serial,
    )
    db.add(device)
    db.flush()
    return device, True


def _part(db: Session, data: tuple, actor: User) -> tuple[Part, bool]:
    sku, name, category, unit, purchase, sale, minimum, quantity = data
    part = db.scalar(select(Part).where(Part.sku == sku))
    if part is not None:
        return part, False
    part = Part(
        name=name,
        sku=sku,
        category=category,
        unit=unit,
        quantity_on_hand=quantity,
        min_quantity=minimum,
        purchase_price=Decimal(str(purchase)),
        sale_price=Decimal(str(sale)),
    )
    db.add(part)
    db.flush()
    db.add(
        StockMovement(
            part_id=part.id,
            type=StockMovementType.receipt,
            quantity_delta=quantity,
            unit_purchase_price=part.purchase_price,
            unit_sale_price=part.sale_price,
            user_id=actor.id,
            comment="Стартовый остаток демо-данных",
        )
    )
    audit.log(
        db,
        actor,
        "stock.receipt",
        "part",
        part.id,
        f"Поступление {part.sku}: +{quantity}",
    )
    return part, True


def _order(
    db: Session,
    number: str,
    client: Client,
    device: Device,
    status: OrderStatus,
    actor: User,
    days_ago: int,
    *,
    accepted_days: int | None = None,
    completed_days: int | None = None,
    issued_days: int | None = None,
    approved_total: Decimal | None = None,
) -> tuple[RepairOrder, bool]:
    order = db.scalar(select(RepairOrder).where(RepairOrder.number == number))
    if order is not None:
        return order, False
    now = datetime.now(UTC)
    order = RepairOrder(
        number=number,
        client_id=client.id,
        device_id=device.id,
        reported_problem="Неисправность, описанная клиентом при приёмке.",
        intake_condition="Устройство без видимых повреждений.",
        accessories="Зарядное устройство",
        status=status,
        created_by=actor.id,
        created_at=now - timedelta(days=days_ago),
        updated_at=now - timedelta(days=max(days_ago - 1, 0)),
        accepted_at=now - timedelta(days=accepted_days) if accepted_days else None,
        completed_at=now - timedelta(days=completed_days) if completed_days else None,
        issued_at=now - timedelta(days=issued_days) if issued_days else None,
        approved_total=approved_total,
    )
    db.add(order)
    db.flush()
    return order, True


def _assign(
    db: Session, order: RepairOrder, master: User, actor: User
) -> None:
    existing = db.scalar(
        select(OrderAssignment.id).where(
            OrderAssignment.order_id == order.id,
            OrderAssignment.master_id == master.id,
            OrderAssignment.unassigned_at.is_(None),
        )
    )
    if existing is None:
        db.add(
            OrderAssignment(
                order_id=order.id,
                master_id=master.id,
                assigned_by=actor.id,
            )
        )


def _history(
    db: Session,
    order: RepairOrder,
    from_status: OrderStatus | None,
    to_status: OrderStatus,
    actor: User,
    days_ago: int,
    comment: str | None = None,
) -> None:
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=from_status,
            to_status=to_status,
            changed_by=actor.id,
            comment=comment,
            created_at=datetime.now(UTC) - timedelta(days=days_ago),
        )
    )


def _payment(
    db: Session,
    order: RepairOrder,
    actor: User,
    amount: Decimal,
    days_ago: int,
) -> Payment:
    payment = Payment(
        order_id=order.id,
        amount=amount,
        method=PaymentMethod.card,
        paid_at=datetime.now(UTC) - timedelta(days=days_ago),
        created_by=actor.id,
    )
    db.add(payment)
    db.flush()
    audit.log(
        db,
        actor,
        "payment.created",
        "payment",
        payment.id,
        f"Платёж {amount} по заявке {order.number}",
    )
    return payment


def seed_demo_data(db: Session, password: str) -> tuple[int, int]:
    users_created = ensure_users(db, password)
    if _marker(db):
        db.commit()
        return 0, 1

    created = users_created
    users = {user.username: user for user in db.scalars(select(User)).all()}
    manager = users["manager"]
    master = users["master"]
    master2 = users["master2"]

    clients = []
    for full_name, phone, email in CLIENTS:
        client, is_new = _client(db, full_name, phone, email)
        clients.append(client)
        created += int(is_new)

    devices = []
    for client_index, device_type, brand, model, serial in DEVICES:
        device, is_new = _device(
            db, clients[client_index], device_type, brand, model, serial
        )
        devices.append(device)
        created += int(is_new)

    parts = []
    for data in PARTS:
        part, is_new = _part(db, data, manager)
        parts.append(part)
        created += int(is_new)

    order_specs = (
        ("SD-2026-100001", 0, 0, OrderStatus.new, 12, 12, None, None, None),
        ("SD-2026-100002", 1, 1, OrderStatus.accepted, 10, 10, None, None, None),
        ("SD-2026-100003", 2, 2, OrderStatus.diagnostics, 8, 8, None, None, None),
        ("SD-2026-100004", 3, 3, OrderStatus.estimate_pending, 7, 7, None, None, None),
        ("SD-2026-100005", 4, 4, OrderStatus.waiting_parts, 6, 6, None, None, None),
        ("SD-2026-100006", 5, 5, OrderStatus.in_repair, 5, 5, None, None, None),
        ("SD-2026-100007", 6, 6, OrderStatus.in_repair, 20, 19, 15, None, Decimal("8500.00")),
        ("SD-2026-100008", 7, 7, OrderStatus.issued, 25, 24, 20, 19, Decimal("8500.00")),
    )
    orders = {}
    for number, client_i, device_i, status, days, accepted, completed, issued, total in order_specs:
        order, is_new = _order(
            db,
            number,
            clients[client_i],
            devices[device_i],
            status,
            manager,
            days,
            accepted_days=accepted,
            completed_days=completed,
            issued_days=issued,
            approved_total=total,
        )
        orders[number] = order
        created += int(is_new)

    first, second, third, fourth, fifth, sixth, reopened, completed_order = (
        orders["SD-2026-100001"],
        orders["SD-2026-100002"],
        orders["SD-2026-100003"],
        orders["SD-2026-100004"],
        orders["SD-2026-100005"],
        orders["SD-2026-100006"],
        orders["SD-2026-100007"],
        orders["SD-2026-100008"],
    )

    for order, assigned_master in (
        (first, master),
        (second, master2),
        (third, master),
        (fourth, master2),
        (fifth, master),
        (sixth, master2),
        (reopened, master),
        (completed_order, master),
    ):
        _assign(db, order, assigned_master, manager)
    _assign(db, completed_order, master2, manager)

    _history(db, first, None, OrderStatus.new, manager, 12)
    _history(db, second, None, OrderStatus.new, manager, 10)
    _history(db, second, OrderStatus.new, OrderStatus.accepted, manager, 10)
    _history(db, third, None, OrderStatus.new, manager, 8)
    _history(db, third, OrderStatus.new, OrderStatus.accepted, manager, 8)
    _history(db, third, OrderStatus.accepted, OrderStatus.diagnostics, manager, 7)
    _history(db, fourth, None, OrderStatus.new, manager, 7)
    _history(db, fourth, OrderStatus.diagnostics, OrderStatus.estimate_pending, manager, 6)
    _history(db, fifth, None, OrderStatus.new, manager, 6)
    _history(db, fifth, OrderStatus.accepted, OrderStatus.waiting_parts, manager, 5)
    _history(db, sixth, None, OrderStatus.new, manager, 5)
    _history(db, sixth, OrderStatus.accepted, OrderStatus.in_repair, manager, 4)

    for order in (reopened, completed_order):
        _history(db, order, None, OrderStatus.new, manager, 25 if order is completed_order else 20)
        _history(
            db,
            order,
            OrderStatus.new,
            OrderStatus.accepted,
            manager,
            24 if order is completed_order else 19,
        )
        _history(
            db,
            order,
            OrderStatus.accepted,
            OrderStatus.diagnostics,
            manager,
            23 if order is completed_order else 18,
        )
        _history(
            db,
            order,
            OrderStatus.diagnostics,
            OrderStatus.estimate_pending,
            manager,
            22 if order is completed_order else 17,
        )
        _history(
            db,
            order,
            OrderStatus.estimate_pending,
            OrderStatus.in_repair,
            manager,
            21 if order is completed_order else 16,
        )
        _history(
            db,
            order,
            OrderStatus.in_repair,
            OrderStatus.ready,
            manager,
            20 if order is completed_order else 15,
        )
        _history(
            db,
            order,
            OrderStatus.ready,
            OrderStatus.issued,
            manager,
            19 if order is completed_order else 14,
            "Устройство выдано клиенту.",
        )

    _history(
        db,
        reopened,
        OrderStatus.issued,
        OrderStatus.in_repair,
        manager,
        2,
        "Клиент вернулся с той же неисправностью.",
    )

    db.add(
        Diagnostic(
            order_id=third.id,
            author_id=master.id,
            description="Устройство включается, но изображение отсутствует.",
            findings="Повреждён шлейф дисплея.",
            proposed_works="Замена дисплея.",
            needed_parts="Дисплей iPhone 12.",
            estimated_cost=Decimal("4500.00"),
        )
    )
    db.add(
        CostEstimate(
            order_id=fourth.id,
            proposed_by=master2.id,
            works_total=Decimal("3000.00"),
            parts_total=Decimal("1500.00"),
            total=Decimal("4500.00"),
            comment="Диагностика и замена компонентов.",
            status=EstimateStatus.pending,
        )
    )
    db.add(
        RepairWork(
            order_id=sixth.id,
            title="Диагностика и чистка",
            executor_id=master2.id,
            performed_at=datetime.now(UTC) - timedelta(days=3),
            cost=Decimal("1800.00"),
            description="Разборка, чистка системы охлаждения.",
        )
    )

    shortage_part = parts[9]
    db.add(
        OrderPart(
            order_id=fifth.id,
            part_id=shortage_part.id,
            quantity=5,
            unit_sale_price=shortage_part.sale_price,
            unit_purchase_price=shortage_part.purchase_price,
            status=OrderPartStatus.pending,
            requested_by=master.id,
        )
    )

    est = CostEstimate(
        order_id=completed_order.id,
        proposed_by=master.id,
        works_total=Decimal("5000.00"),
        parts_total=Decimal("3500.00"),
        total=Decimal("8500.00"),
        comment="Полный ремонт по согласованной смете.",
        status=EstimateStatus.approved,
        decided_by=manager.id,
        decided_at=datetime.now(UTC) - timedelta(days=21),
    )
    db.add(est)
    db.add(
        Diagnostic(
            order_id=completed_order.id,
            author_id=master.id,
            description="Ноутбук не включается после попадания влаги.",
            findings="Повреждены дисплей, аккумулятор и разъём зарядки.",
            proposed_works="Замена компонентов и проверка питания.",
            needed_parts="Дисплей, аккумулятор, разъём зарядки.",
            estimated_cost=Decimal("8500.00"),
        )
    )

    works = (
        ("Замена дисплея", master.id, Decimal("1500.00")),
        ("Замена аккумулятора", master2.id, Decimal("1500.00")),
        ("Замена разъёма зарядки", master.id, Decimal("2000.00")),
    )
    for title, executor_id, cost in works:
        db.add(
            RepairWork(
                order_id=completed_order.id,
                title=title,
                executor_id=executor_id,
                performed_at=datetime.now(UTC) - timedelta(days=20),
                cost=cost,
            )
        )

    used_parts = (
        (parts[0], Decimal("1000.00"), Decimal("800.00")),
        (parts[1], Decimal("1200.00"), Decimal("700.00")),
        (parts[2], Decimal("1300.00"), Decimal("800.00")),
    )
    for part, sale, purchase in used_parts:
        order_part = OrderPart(
            order_id=completed_order.id,
            part_id=part.id,
            quantity=1,
            unit_sale_price=sale,
            unit_purchase_price=purchase,
            status=OrderPartStatus.approved,
            requested_by=master.id,
            decided_by=manager.id,
            decided_at=datetime.now(UTC) - timedelta(days=21),
        )
        db.add(order_part)
        db.flush()
        part.quantity_on_hand -= 1
        db.add(
            StockMovement(
                part_id=part.id,
                type=StockMovementType.write_off,
                quantity_delta=-1,
                unit_purchase_price=purchase,
                unit_sale_price=sale,
                order_id=completed_order.id,
                order_part_id=order_part.id,
                user_id=manager.id,
                comment="Списание по заявке SD-2026-100008",
            )
        )
        audit.log(
            db,
            manager,
            "stock.write_off",
            "part",
            part.id,
            f"Списана запчасть {part.sku} × 1",
        )

    _payment(db, reopened, manager, Decimal("8500.00"), 14)
    reopened_payment = db.scalar(
        select(Payment)
        .where(Payment.order_id == reopened.id)
        .order_by(Payment.id.desc())
    )
    if reopened_payment is not None:
        refund = Refund(
            payment_id=reopened_payment.id,
            order_id=reopened.id,
            amount=Decimal("2000.00"),
            reason="Частичный возврат после повторного обращения",
            created_by=manager.id,
            created_at=datetime.now(UTC) - timedelta(days=10),
        )
        db.add(refund)
        db.flush()
        audit.log(
            db,
            manager,
            "refund.created",
            "refund",
            refund.id,
            f"Возврат {refund.amount} по платежу {reopened_payment.id}",
        )

    _payment(db, completed_order, manager, Decimal("5000.00"), 19)
    _payment(db, completed_order, manager, Decimal("3500.00"), 18)
    audit.log(
        db,
        manager,
        "order.reopened",
        "order",
        reopened.id,
        f"Заявка {reopened.number} повторно открыта",
        {"from_status": OrderStatus.issued.value, "reason": "Повторное обращение"},
    )

    audit.log(
        db,
        None,
        "seed.version",
        "seed",
        None,
        f"seed_version={SEED_VERSION}",
        {"seed_version": SEED_VERSION, "created": created},
    )
    db.commit()
    return created, 0


def main() -> None:
    settings = get_settings()
    if not settings.seed_default_password:
        raise SystemExit(
            "SEED_DEFAULT_PASSWORD не задан: демонстрационные данные не созданы"
        )
    with SessionLocal() as db:
        created, skipped = seed_demo_data(db, settings.seed_default_password)
    if skipped:
        print("Демо-данные уже созданы: пропущено")
    else:
        print(f"Демо-данные готовы: создано {created}, пропущено 0")


if __name__ == "__main__":
    main()
