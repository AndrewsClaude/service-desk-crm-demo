from sqlalchemy.orm import Session

from app.db.enums import OrderStatus
from app.db.models.order import RepairOrder
from app.db.models.order_status_history import OrderStatusHistory
from app.db.models.user import User


def add_history(
    db: Session,
    order: RepairOrder,
    from_status: OrderStatus | None,
    to_status: OrderStatus,
    actor: User,
    comment: str | None = None,
) -> OrderStatusHistory:
    entry = OrderStatusHistory(
        order_id=order.id,
        from_status=from_status,
        to_status=to_status,
        changed_by=actor.id,
        comment=comment,
    )
    db.add(entry)
    return entry
