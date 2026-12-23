import uuid
from datetime import datetime
from typing import Annotated

from fastapi import Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.db import get_session
from app.errors import AppError, conflict, forbidden, not_found
from app.models import STATUSES, OrderHistory, TransportOrder, order_number_seq
from app.schemas import (
    ActionRequest,
    ActionsOut,
    HealthOut,
    HistoryOut,
    OrderCreate,
    OrderList,
    OrderOut,
)
from app.states import ROLES, get_state

app = FastAPI(title="Грузоперевозки: заказы на перевозку")

PREFIX = "/api/v1/transport-orders"

SessionDep = Annotated[Session, Depends(get_session)]
RoleHeader = Annotated[str, Header(alias="X-Role")]
ActorHeader = Annotated[str, Header(alias="X-Actor", min_length=1, max_length=200)]


def error_response(status_code: int, error: str, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": error, "detail": detail})


# все ошибки отдаются в едином формате с полями error и detail
@app.exception_handler(AppError)
def app_error_handler(request: Request, exc: AppError):
    return error_response(exc.status_code, exc.error, exc.detail)


@app.exception_handler(RequestValidationError)
def validation_error_handler(request: Request, exc: RequestValidationError):
    parts = []
    for err in exc.errors():
        place = ".".join(str(p) for p in err["loc"])
        parts.append(f"{place}: {err['msg']}")
    return error_response(422, "validation_error", "; ".join(parts))


@app.exception_handler(StarletteHTTPException)
def http_error_handler(request: Request, exc: StarletteHTTPException):
    return error_response(exc.status_code, "http_error", str(exc.detail))


def check_role(role: str):
    if role not in ROLES:
        raise forbidden(f"Неизвестная роль {role}")


def load_order(session: Session, order_id: uuid.UUID, lock: bool = False) -> TransportOrder:
    query = select(TransportOrder).where(TransportOrder.id == order_id)
    if lock:
        query = query.with_for_update()
    order = session.scalar(query)
    if order is None:
        raise not_found(f"Заказ {order_id} не найден")
    return order


@app.post(f"{PREFIX}", status_code=201, response_model=OrderOut)
def create_order(data: OrderCreate, session: SessionDep, role: RoleHeader, actor: ActorHeader):
    check_role(role)
    if role != "customer":
        raise forbidden("Создать заказ может только заказчик (customer)")
    with session.begin():
        number = session.scalar(select(order_number_seq.next_value()))
        order = TransportOrder(
            number=f"TO-{number:06d}",
            status="new",
            **data.model_dump(exclude={"comment"}),
        )
        session.add(order)
        session.flush()
        session.add(
            OrderHistory(
                order_id=order.id,
                action="create",
                from_status=None,
                to_status="new",
                actor_role=role,
                actor=actor,
                comment=data.comment,
            )
        )
    session.refresh(order)
    return order


@app.get(f"{PREFIX}/{{order_id}}", response_model=OrderOut)
def get_order(order_id: uuid.UUID, session: SessionDep):
    return load_order(session, order_id)


@app.get(f"{PREFIX}", response_model=OrderList)
def list_orders(
    session: SessionDep,
    status: Annotated[list[str] | None, Query()] = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    customer_name: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    conditions = []
    if status:
        unknown = set(status) - set(STATUSES)
        if unknown:
            raise AppError(422, "validation_error", f"Неизвестный статус: {', '.join(unknown)}")
        conditions.append(TransportOrder.status.in_(status))
    if created_from:
        conditions.append(TransportOrder.created_at >= created_from)
    if created_to:
        conditions.append(TransportOrder.created_at <= created_to)
    if customer_name:
        conditions.append(TransportOrder.customer_name.ilike(f"%{customer_name}%"))

    total = session.scalar(select(func.count()).select_from(TransportOrder).where(*conditions))
    items = session.scalars(
        select(TransportOrder)
        .where(*conditions)
        .order_by(TransportOrder.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return OrderList(items=items, total=total)


@app.get(f"{PREFIX}/{{order_id}}/actions", response_model=ActionsOut)
def list_actions(order_id: uuid.UUID, session: SessionDep, role: RoleHeader):
    check_role(role)
    order = load_order(session, order_id)
    state = get_state(order.status)
    return ActionsOut(status=order.status, role=role, actions=state.available_actions(role))


@app.post(f"{PREFIX}/{{order_id}}/actions/{{action}}", response_model=OrderOut)
def perform_action(
    order_id: uuid.UUID,
    action: str,
    session: SessionDep,
    role: RoleHeader,
    actor: ActorHeader,
    data: ActionRequest | None = None,
):
    check_role(role)
    data = data or ActionRequest()
    # поля, статус и запись истории меняются в одной транзакции
    with session.begin():
        order = load_order(session, order_id, lock=True)
        state = get_state(order.status)
        if action not in state.actions:
            raise conflict(f"Действие {action} недопустимо в состоянии {order.status}")
        if role not in state.actions[action]:
            raise forbidden(f"Роль {role} не может выполнить действие {action}")
        from_status = order.status
        order.status = state.handle(action, order, data)
        session.add(
            OrderHistory(
                order_id=order.id,
                action=action,
                from_status=from_status,
                to_status=order.status,
                actor_role=role,
                actor=actor,
                comment=data.comment,
            )
        )
    session.refresh(order)
    return order


@app.get(f"{PREFIX}/{{order_id}}/history", response_model=list[HistoryOut])
def get_history(order_id: uuid.UUID, session: SessionDep):
    load_order(session, order_id)
    return session.scalars(
        select(OrderHistory)
        .where(OrderHistory.order_id == order_id)
        .order_by(OrderHistory.occurred_at, OrderHistory.id)
    ).all()


@app.get("/health", response_model=HealthOut)
def health(session: SessionDep):
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return error_response(503, "db_unavailable", "База данных недоступна")
    return HealthOut(status="ok", db="ok")
