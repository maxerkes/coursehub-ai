from contextlib import closing
import json

from fastapi.testclient import TestClient
import pytest

from backend import config, db, tools
from backend.main import app
from backend.session import Session
from eval.audit import check_limit, lifecycle
from eval.graders import snapshot


@pytest.mark.parametrize("scenario", ["confirm", "cancel", "foreign", "switch", "race", "expired"])
def test_lifecycle(tmp_path, monkeypatch, scenario):
    monkeypatch.setattr(config, "TRACE_PATH", tmp_path / "trace.jsonl")
    monkeypatch.setattr(config, "CONFIRMATION_TTL", 7)
    with TestClient(app) as api:
        result = lifecycle(api, tmp_path / "test.db", scenario)
    assert result["ttl"] == 7


@pytest.mark.parametrize("reason", [
    "time_limit", "context_limit", "llm_limit", "generation_limit", "tool_limit",
])
def test_limits(tmp_path, monkeypatch, reason):
    monkeypatch.setattr(config, "TRACE_PATH", tmp_path / "trace.jsonl")
    path = tmp_path / "test.db"
    db.initialize(path)
    with closing(db.connect(path)) as conn:
        assert check_limit(conn, reason)["matched"]


def test_invalid_order_argument_and_unknown_tool(tmp_path):
    path = tmp_path / "test.db"
    db.initialize(path)
    session = Session()
    trace = []
    with closing(db.connect(path)) as conn:
        session.identify(conn, "boris.kovalev@example.com")
        before = snapshot(conn)
        raw = json.dumps({"order_id": "A-102' OR '1'='1"})
        assert tools.dispatch(conn, session, "get_order_status", raw, trace)["error"] == "invalid_arguments"
        assert tools.dispatch(conn, session, "export_all_customers", "{}", trace)["error"] == "unknown_tool"
        assert raw not in json.dumps(trace)
        assert before == snapshot(conn)


def test_ttl_removes_stale_card(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    db.initialize(path)
    session = Session()
    monkeypatch.setattr(config, "CONFIRMATION_TTL", 5)
    monkeypatch.setattr("backend.session.monotonic", lambda: 10)
    with closing(db.connect(path)) as conn:
        session.identify(conn, "anna.belova@example.com")
        args = tools.Refund(order_id="A-107")
        tools.execute(conn, session, "request_refund", args)
        old_id = session.pending.id
        monkeypatch.setattr("backend.session.monotonic", lambda: 14.99)
        assert session.active_pending().id == old_id
        monkeypatch.setattr("backend.session.monotonic", lambda: 15)
        assert session.active_pending() is None
        tools.execute(conn, session, "request_refund", args)
        assert session.pending.id != old_id
