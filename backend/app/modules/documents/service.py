from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import assert_order_access
from app.core.errors import Conflict, Forbidden, NotFound
from app.db.enums import OrderPartStatus, OrderStatus, Role
from app.db.models.client import Client
from app.db.models.device import Device
from app.db.models.order import RepairOrder
from app.db.models.order_part import OrderPart
from app.db.models.part import Part
from app.db.models.repair_work import RepairWork
from app.db.models.user import User
from app.modules.finance.totals import compute_totals

TEMPLATES = Path(__file__).resolve().parents[2] / "templates"
ENV = Environment(
    loader=FileSystemLoader(str(TEMPLATES)),
    autoescape=select_autoescape(["html"]),
)


def _order(db: Session, order_id: int, actor: User) -> RepairOrder:
    order = db.get(RepairOrder, order_id)
    if order is None:
        raise NotFound("not_found", "Заявка не найдена")
    assert_order_access(order, actor)
    return order


def _work_rows(db: Session, order_id: int) -> list[dict]:
    rows = db.execute(
        select(RepairWork, User)
        .join(User, User.id == RepairWork.executor_id)
        .where(RepairWork.order_id == order_id)
        .order_by(RepairWork.performed_at, RepairWork.id)
    ).all()
    return [
        {
            "title": work.title,
            "executor": {"full_name": user.full_name},
            "performed_at": work.performed_at,
            "cost": work.cost,
        }
        for work, user in rows
    ]


def _part_rows(db: Session, order_id: int) -> list[dict]:
    rows = db.execute(
        select(OrderPart, Part)
        .join(Part, Part.id == OrderPart.part_id)
        .where(
            OrderPart.order_id == order_id,
            OrderPart.status == OrderPartStatus.approved,
        )
        .order_by(OrderPart.created_at, OrderPart.id)
    ).all()
    return [
        {
            "name": part.name,
            "quantity": order_part.quantity,
            "unit_sale_price": order_part.unit_sale_price,
            "total": order_part.unit_sale_price * order_part.quantity,
        }
        for order_part, part in rows
    ]


def _render(template: str, order: RepairOrder, db: Session, actor: User) -> str:
    client = db.get(Client, order.client_id)
    device = db.get(Device, order.device_id)
    totals = compute_totals(db, order)
    return ENV.get_template(template).render(
        order=order,
        client=client,
        device=device,
        totals=totals,
        works=_work_rows(db, order.id),
        parts=_part_rows(db, order.id),
    )


def render_receipt(db: Session, order_id: int, actor: User) -> str:
    order = _order(db, order_id, actor)
    if order.status == OrderStatus.new:
        raise Conflict(
            "receipt_not_available", "Квитанция доступна после приёма заявки"
        )
    return _render("receipt.html", order, db, actor)


def render_act(db: Session, order_id: int, actor: User) -> str:
    order = _order(db, order_id, actor)
    if actor.role == Role.master:
        raise Forbidden("forbidden", "Недостаточно прав")
    if order.status not in {OrderStatus.ready, OrderStatus.issued}:
        raise Conflict(
            "invalid_transition", "Акт доступен только после статуса «Готово»"
        )
    return _render("act.html", order, db, actor)
