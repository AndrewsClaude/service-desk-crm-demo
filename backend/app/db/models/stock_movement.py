from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.enums import StockMovementType, pg_enum


class StockMovement(Base):
    __tablename__ = "stock_movements"
    __table_args__ = (
        CheckConstraint("quantity_delta <> 0", name="ck_stock_movements_quantity_delta_non_zero"),
        UniqueConstraint("order_part_id", name="uq_stock_movements_order_part_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    part_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("parts.id", ondelete="RESTRICT"), nullable=False
    )
    type: Mapped[StockMovementType] = mapped_column(
        pg_enum(StockMovementType, "stock_movement_type"), nullable=False
    )
    quantity_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_purchase_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    unit_sale_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    order_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("repair_orders.id", ondelete="RESTRICT")
    )
    order_part_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("order_parts.id", ondelete="RESTRICT")
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
