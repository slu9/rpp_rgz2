# модель состояний заказа на перевозку, паттерн состояние
from decimal import Decimal
from typing import ClassVar

from app.errors import unprocessable

ROLES = ("customer", "dispatcher", "carrier", "warehouse", "system")

MAX_WEIGHT_KG = Decimal(20000)

ORDER_FIELDS = (
    "cargo_description",
    "weight_kg",
    "max_price",
    "pickup_address",
    "delivery_address",
    "pickup_date",
)


def apply_fields(order, data, allowed):
    # переносит в заказ переданные поля, которые разрешено менять этим действием
    for field, value in data.model_dump(exclude_none=True).items():
        if field in allowed:
            setattr(order, field, value)


class OrderState:
    # actions: для каждого действия перечислены роли, которым оно доступно
    code: str = ""
    actions: ClassVar[dict[str, tuple[str, ...]]] = {}

    def available_actions(self, role):
        return [action for action, roles in self.actions.items() if role in roles]

    def handle(self, action, order, data):
        # выполняет действие и возвращает код нового состояния
        return getattr(self, action)(order, data)

    def cancel(self, order, data):
        return "cancelled"


class NewState(OrderState):
    code = "new"
    actions: ClassVar[dict[str, tuple[str, ...]]] = {
        "accept": ("dispatcher",),
        "reject": ("dispatcher",),
        "send_back": ("dispatcher",),
        "cancel": ("customer",),
    }

    def accept(self, order, data):
        if order.weight_kg > MAX_WEIGHT_KG:
            raise unprocessable("Вес груза больше 20 000 кг, заказ можно только отклонить")
        return "accepted"

    def reject(self, order, data):
        if order.weight_kg <= MAX_WEIGHT_KG:
            raise unprocessable("Отклонить можно только заказ с весом груза больше 20 000 кг")
        return "rejected"

    def send_back(self, order, data):
        return "needs_revision"


class NeedsRevisionState(OrderState):
    code = "needs_revision"
    actions: ClassVar[dict[str, tuple[str, ...]]] = {
        "resubmit": ("customer",),
        "expire": ("system",),
        "cancel": ("customer",),
    }

    def resubmit(self, order, data):
        apply_fields(order, data, ORDER_FIELDS)
        return "new"

    def expire(self, order, data):
        return "expired"


class AcceptedState(OrderState):
    code = "accepted"
    actions: ClassVar[dict[str, tuple[str, ...]]] = {
        "offer": ("dispatcher",),
        "cancel": ("customer",),
    }

    def offer(self, order, data):
        if data.carrier_name is None or data.price is None:
            raise unprocessable("Для предложения перевозчику нужны carrier_name и price")
        if data.price > order.max_price:
            raise unprocessable("Ставка перевозчика больше предельной цены заказчика")
        apply_fields(order, data, ("carrier_name", "price"))
        return "awaiting_carrier"


class AwaitingCarrierState(OrderState):
    code = "awaiting_carrier"
    actions: ClassVar[dict[str, tuple[str, ...]]] = {
        "confirm": ("carrier",),
        "decline": ("carrier",),
        "cancel": ("customer",),
    }

    def confirm(self, order, data):
        return "preparing"

    def decline(self, order, data):
        order.carrier_name = None
        order.price = None
        return "accepted"


class PreparingState(OrderState):
    # параллельные ветви: склад готовит груз, диспетчер оформляет документы,
    # статус меняется, когда завершены обе ветви
    code = "preparing"
    actions: ClassVar[dict[str, tuple[str, ...]]] = {
        "prepare_cargo": ("warehouse",),
        "prepare_documents": ("dispatcher",),
    }

    def prepare_cargo(self, order, data):
        if order.cargo_ready:
            raise unprocessable("Груз уже подготовлен")
        order.cargo_ready = True
        return "ready_to_ship" if order.documents_ready else "preparing"

    def prepare_documents(self, order, data):
        if order.documents_ready:
            raise unprocessable("Документы уже оформлены")
        order.documents_ready = True
        return "ready_to_ship" if order.cargo_ready else "preparing"


class ReadyToShipState(OrderState):
    code = "ready_to_ship"
    actions: ClassVar[dict[str, tuple[str, ...]]] = {"dispatch": ("system",)}

    def dispatch(self, order, data):
        return "in_transit"


class InTransitState(OrderState):
    code = "in_transit"
    actions: ClassVar[dict[str, tuple[str, ...]]] = {"deliver": ("carrier",)}

    def deliver(self, order, data):
        return "delivered"


class DeliveredState(OrderState):
    code = "delivered"


class RejectedState(OrderState):
    code = "rejected"


class CancelledState(OrderState):
    code = "cancelled"


class ExpiredState(OrderState):
    code = "expired"


STATE_CLASSES = {
    cls.code: cls
    for cls in (
        NewState,
        NeedsRevisionState,
        AcceptedState,
        AwaitingCarrierState,
        PreparingState,
        ReadyToShipState,
        InTransitState,
        DeliveredState,
        RejectedState,
        CancelledState,
        ExpiredState,
    )
}


def get_state(status):
    # объект состояния восстанавливается по значению status при каждом запросе
    return STATE_CLASSES[status]()
