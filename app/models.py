import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    Sequence,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

STATUSES = (
    "new",
    "needs_revision",
    "accepted",
    "awaiting_carrier",
    "preparing",
    "ready_to_ship",
    "in_transit",
    "delivered",
    "rejected",
    "cancelled",
    "expired",
)

# последовательность для человекочитаемого номера заказа
order_number_seq = Sequence("transport_order_number_seq", metadata=Base.metadata)

status_list = ", ".join(f"'{s}'" for s in STATUSES)


class TransportOrder(Base):
    __tablename__ = "transport_orders"
    __table_args__ = (
        CheckConstraint(f"status IN ({status_list})", name="ck_transport_orders_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    customer_name: Mapped[str] = mapped_column(String(200), nullable=False)
    cargo_description: Mapped[str] = mapped_column(String(500), nullable=False)
    weight_kg: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    max_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    pickup_address: Mapped[str] = mapped_column(String(300), nullable=False)
    delivery_address: Mapped[str] = mapped_column(String(300), nullable=False)
    pickup_date: Mapped[date] = mapped_column(Date, nullable=False)
    carrier_name: Mapped[str | None] = mapped_column(String(200))
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    cargo_ready: Mapped[bool] = mapped_column(nullable=False, default=False)
    documents_ready: Mapped[bool] = mapped_column(nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class OrderHistory(Base):
    __tablename__ = "transport_order_history"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transport_orders.id"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(30))
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(30), nullable=False)
    actor: Mapped[str] = mapped_column(String(200), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
