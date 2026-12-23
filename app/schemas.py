import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class OrderCreate(BaseModel):
    customer_name: str = Field(min_length=1, max_length=200)
    cargo_description: str = Field(min_length=1, max_length=500)
    weight_kg: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    max_price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    pickup_address: str = Field(min_length=1, max_length=300)
    delivery_address: str = Field(min_length=1, max_length=300)
    pickup_date: date
    comment: str | None = None


# тело запроса действия: комментарий и изменяемые поля заказа
class ActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comment: str | None = None
    cargo_description: str | None = Field(default=None, min_length=1, max_length=500)
    weight_kg: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    max_price: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    pickup_address: str | None = Field(default=None, min_length=1, max_length=300)
    delivery_address: str | None = Field(default=None, min_length=1, max_length=300)
    pickup_date: date | None = None
    carrier_name: str | None = Field(default=None, min_length=1, max_length=200)
    price: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    number: str
    status: str
    customer_name: str
    cargo_description: str
    weight_kg: Decimal
    max_price: Decimal
    pickup_address: str
    delivery_address: str
    pickup_date: date
    carrier_name: str | None
    price: Decimal | None
    cargo_ready: bool
    documents_ready: bool
    created_at: datetime
    updated_at: datetime


class OrderList(BaseModel):
    items: list[OrderOut]
    total: int


class ActionsOut(BaseModel):
    status: str
    role: str
    actions: list[str]


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: uuid.UUID
    action: str
    from_status: str | None
    to_status: str
    actor_role: str
    actor: str
    comment: str | None
    occurred_at: datetime


class HealthOut(BaseModel):
    status: str
    db: str
