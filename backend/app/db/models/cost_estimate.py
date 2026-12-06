from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.enums import EstimateStatus, pg_enum


class CostEstimate(Base):
    __tablename__ = "cost_estimates"
    __table_args__ = (
        CheckConstraint("total >= 0", name="ck_cost_estimates_total_non_negative"),
        Index(
            "uq_cost_estimates_pending",
            "order_id",
            unique=True,
            postgresql_where="status = 'pending'",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("repair_orders.id", ondelete="RESTRICT"), nullable=False
    )
    proposed_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    works_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    parts_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    status: Mapped[EstimateStatus] = mapped_column(
        pg_enum(EstimateStatus, "estimate_status"),
        nullable=False,
        default=EstimateStatus.pending,
        server_default=EstimateStatus.pending.value,
    )
    decided_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="RESTRICT")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
