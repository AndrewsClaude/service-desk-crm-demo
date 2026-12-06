from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.enums import OrderPartStatus, pg_enum


class OrderPart(Base):
    __tablename__ = "order_parts"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_parts_quantity_positive"),
        Index(
            "uq_order_parts_active",
            "order_id",
            "part_id",
            unique=True,
            postgresql_where="status IN ('pending', 'approved')",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("repair_orders.id", ondelete="RESTRICT"), nullable=False
    )
    part_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("parts.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_sale_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit_purchase_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[OrderPartStatus] = mapped_column(
        pg_enum(OrderPartStatus, "order_part_status"),
        nullable=False,
        default=OrderPartStatus.pending,
        server_default=OrderPartStatus.pending.value,
    )
    requested_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    decided_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="RESTRICT")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
