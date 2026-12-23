import pytest
from fastapi.testclient import TestClient

from backend import config, db
from backend.chat import sessions
from backend.main import app
from backend.session import Pending

ANNA = "anna.belova@example.com"
BORIS = "boris.kovalev@example.com"


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "portal.db"
    db.initialize(path)
    monkeypatch.setattr(config, "DB_PATH", path)
    with TestClient(app) as api:
        yield api
    sessions.clear()


def create(client):
    return {"X-Session-Id": client.post("/api/sessions").json()["session_id"]}


def identify(client, headers, email):
    return client.post("/api/session/identify", headers=headers, json={"email": email})


def test_catalog(client):
    catalog = client.get("/api/courses").json()
    assert len(catalog) == 10
    for item in catalog:
        assert item["summary"]
        details = client.get(f"/api/courses/{item['id']}").json()
        assert details.pop("details")
        assert item == details
    assert catalog[6]["price"] == 8900
    assert client.get("/api/courses/99").status_code == 404


@pytest.mark.parametrize("endpoint", ["overview", "orders", "certificates"])
def test_scoped(client, endpoint):
    first, second = create(client), create(client)
    url = "/api/me/" + endpoint
    assert client.get(url).status_code == 422
    assert client.get(url, headers={"X-Session-Id": "fake"}).status_code == 404
    assert client.get(url, headers=first).status_code == 401
    assert identify(client, first, BORIS).status_code == 200
    assert identify(client, second, ANNA).status_code == 200
    for param in ("customer_id=3", "email=" + ANNA, "order_id=A-105"):
        assert client.get(url + "?" + param, headers=first).status_code == 422
    result = client.get(url, headers=first)
    assert result.headers["cache-control"] == "no-store"
    assert "A-105" not in result.text and "comment" not in result.text
    if endpoint == "overview":
        assert result.json()["progress"] == 10
        assert result.json()["order_count"] == 2 and result.json()["course_count"] == 1
    if endpoint == "orders":
        rows = {r["id"]: r for r in client.get(url, headers=second).json()}
        assert rows["A-107"]["amount"] == 7920
        assert rows["A-104"]["refund"]["amount"] == 3900
        assert rows["A-109"]["status"] == "cancelled"


def test_identification(client):
    headers = create(client)
    assert client.get("/api/session", headers=headers).json()["customer"] is None
    assert client.post("/api/session/identify", headers=headers,
                       json={"customer_id": 1, "email": ANNA}).status_code == 422
    assert identify(client, headers, BORIS.upper()).json()["customer"]["email"] == BORIS
    session = sessions[headers["X-Session-Id"]]
    session.history.append({"role": "user", "content": BORIS})
    session.pending = Pending(1, "A-102", 8900, None)
    card = session.pending.id
    assert identify(client, headers, "boris.kim@example.com").status_code == 200
    assert not session.history and not session.pending
    assert client.post(f"/api/confirmations/{card}/confirm",
                       json={"session_id": session.id}).status_code == 409
    assert client.get("/api/me/certificates", headers=headers).json()[0]["order_id"] == "A-110"
    assert any(
        o["certificate_date"] == "2026-08-01" for o in client.get("/api/me/orders", headers=headers).json())
    assert identify(client, headers, None).json()["customer"] is None
    assert identify(client, headers, "unknown@example.com").status_code == 422
    assert client.get("/api/me/orders", headers=headers).status_code == 401
