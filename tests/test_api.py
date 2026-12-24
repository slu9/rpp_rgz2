import pytest
from fastapi.testclient import TestClient

from app.main import app

URL = "/api/v1/transport-orders"

ORDER = {
    "customer_name": "ООО Сибирские окна",
    "cargo_description": "Оконные блоки, 12 паллет",
    "weight_kg": "3500",
    "max_price": "60000",
    "pickup_address": "Новосибирск, ул. Станционная, 30",
    "delivery_address": "Томск, ул. Пушкина, 63",
    "pickup_date": "2026-12-25",
}


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def headers(role):
    return {"X-Role": role, "X-Actor": "tester"}


def create_order(client, **fields):
    response = client.post(URL, json={**ORDER, **fields}, headers=headers("customer"))
    assert response.status_code == 201
    return response.json()


def act(client, order_id, action, role):
    return client.post(f"{URL}/{order_id}/actions/{action}", json={}, headers=headers(role))


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}


def test_create_order(client):
    order = create_order(client)
    assert order["status"] == "accepted"

    history = client.get(f"{URL}/{order['id']}/history").json()
    assert history[0]["action"] == "create"
    assert history[0]["from_status"] is None


def test_perform_action(client):
    order = create_order(client)
    response = act(client, order["id"], "accept", "dispatcher")
    assert response.status_code == 200
    assert response.json()["status"] == "accepted"


def test_action_not_allowed_in_state(client):
    order = create_order(client)
    response = act(client, order["id"], "deliver", "carrier")
    assert response.status_code == 409
    assert response.json()["error"] == "invalid_state"


def test_condition_failed(client):
    order = create_order(client, weight_kg="25000")
    response = act(client, order["id"], "accept", "dispatcher")
    assert response.status_code == 422
    assert response.json()["error"] == "condition_failed"
