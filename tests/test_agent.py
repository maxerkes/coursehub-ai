from contextlib import closing
import json
from types import SimpleNamespace as Obj

from fastapi.testclient import TestClient
from openai import OpenAIError
import pytest

from backend import agent, config, db, shop
from backend.chat import sessions
from backend.main import app

BORIS = "boris.kovalev@example.com"
ANNA = "anna.belova@example.com"
api = TestClient(app)


def session():
    return api.post("/api/sessions").json()["session_id"]


def chat(sid, message="Привет"):
    r = api.post("/api/chat", json={"session_id": sid, "message": message})
    assert r.status_code == 200
    return r.json()


def call(name="get_order_status", raw='{"order_id":"A-102"}'):
    return Obj(function=Obj(name=name, arguments=raw))


def reply(*calls, text="Готово"):
    for i, c in enumerate(calls):
        c.id = f"call_{i}"
    msg = Obj(content=text, tool_calls=calls)
    return Obj(choices=[Obj(message=msg, finish_reason="tool_calls" if calls else "stop")],
               usage=Obj(prompt_tokens=10, completion_tokens=2, total_tokens=12))


@pytest.fixture
def model(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "TRACE_PATH", tmp_path / "trace.jsonl")
    db.initialize(config.DB_PATH)
    queue, seen = [], []

    def complete(messages, timeout):
        seen.append(messages)
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(agent, "complete", complete)
    yield queue, seen
    sessions.clear()


def trace():
    return json.loads(config.TRACE_PATH.read_text("utf-8").splitlines()[-1])


def test_text(model):
    queue, _ = model
    queue.append(reply())
    result = chat(session())
    assert result["message"] == "Готово"
    assert result["run_id"] == trace()["run_id"]
    assert trace()["total_tokens"] == 12


@pytest.mark.parametrize("parallel", [False, True])
def test_calls(model, parallel):
    queue, seen = model
    a, b = call(), call("check_refund_eligibility")
    queue.extend([reply(a, b)] if parallel else [reply(a), reply(b)])
    queue.append(reply())
    assert chat(session(), BORIS)["status"] == "completed"
    assert trace()["total_tokens"] == 12 * len(seen)
    assert trace()["tool_calls"] == 2
    messages = seen[-1]
    for i, msg in enumerate(messages):
        for j, c in enumerate(msg.get("tool_calls", [])):
            tool = messages[i+j+1]
            assert tool["tool_call_id"] == c["id"]
            assert json.loads(tool["content"])["ok"]
    assert BORIS not in config.TRACE_PATH.read_text("utf-8")


@pytest.mark.parametrize("tool,error", [
    (call("confirm_refund"), "unknown_tool"),
    (call(raw="{"), "invalid_json"),
    (call(raw='{"order_id":102}'), "invalid_arguments"),
    (call(raw='{"order_id":"A-102","customer_id":1}'), "invalid_arguments"),
    (call(), "email_required"),
])
def test_errors(model, tool, error):
    queue, seen = model
    queue.extend([reply(tool), reply()])
    chat(session())
    assert json.loads(seen[-1][-1]["content"])["error"] == error
    assert trace()["errors"] == [error]


def test_limits(model, monkeypatch):
    queue, _ = model
    monkeypatch.setattr(config, "MAX_LLM_CALLS", 1)
    queue.extend([reply(call()), reply(call(), call())])
    assert chat(session())["finish_reason"] == "llm_limit"
    monkeypatch.setattr(config, "MAX_TOOL_CALLS", 1)
    assert chat(session())["finish_reason"] == "tool_limit"
    monkeypatch.setattr(config, "RUN_TIMEOUT", 0)
    assert chat(session())["finish_reason"] == "time_limit"


def test_invalid_response(model):
    queue, _ = model
    queue.extend([reply(text=""), OpenAIError("private")])
    assert chat(session())["finish_reason"] == "empty_response"
    assert chat(session())["finish_reason"] == "llm_error"
    assert "private" not in str(trace())


def prepare(model, sid):
    queue, _ = model
    queue.extend([reply(call("request_refund")), reply()])
    result = chat(sid, BORIS)
    assert result["status"] == "awaiting_confirmation"
    with closing(db.connect(config.DB_PATH)) as conn:
        assert shop.get_refund(conn, BORIS, "A-102") is None
    return "/api/confirmations/" + result["confirmation"]["id"]


def resolve(sid, url, action="confirm"):
    return api.post(url + "/" + action, json={"session_id": sid})


@pytest.mark.parametrize("action", ["confirm", "cancel"])
def test_confirmation(model, action):
    owner, other = session(), session()
    url = prepare(model, owner)
    assert resolve(other, url).status_code == 409
    assert resolve(owner, url, action).status_code == 200
    assert resolve(owner, url).status_code == 409
    with closing(db.connect(config.DB_PATH)) as conn:
        assert bool(shop.get_refund(conn, BORIS, "A-102")) == (action == "confirm")


def test_first_email_retains_question(model):
    queue, seen = model
    sid = session()
    question = "Назови статус A-105"
    queue.extend([reply(text="Укажите email"), reply()])
    chat(sid, question)
    chat(sid, ANNA)
    assert [m["content"] for m in seen[-1][1:]] == [question, "Укажите email", ANNA]
    assert sessions[sid].customer_id == 3


def test_repeated_email_keeps_history_and_confirmation(model):
    queue, seen = model
    sid = session()
    url = prepare(model, sid)
    history = sessions[sid].history.copy()
    queue.append(reply())
    chat(sid, BORIS.upper())
    assert seen[-1][1:-1] == history
    assert resolve(sid, url, "cancel").status_code == 200


def test_change_email(model):
    queue, seen = model
    owner = session()
    url = prepare(model, owner)
    queue.append(reply())
    chat(owner, ANNA)
    assert BORIS not in str(seen[-1])
    assert seen[-1][1:] == [{"role": "user", "content": ANNA}]
    assert sessions[owner].pending is None
    assert resolve(owner, url).status_code == 409
    assert sessions[owner].customer_id == 3
    assert chat(owner, "unknown@example.com")["status"] == "error"
    assert sessions[owner].email is None


def test_recheck(model):
    owner = session()
    url = prepare(model, owner)
    with closing(db.connect(config.DB_PATH)) as conn, conn:
        conn.execute("UPDATE orders SET progress_pct=30 WHERE id='A-102'")
    assert resolve(owner, url).status_code == 409
    assert resolve(owner, url).status_code == 409


def test_isolation(model):
    queue, seen = model
    queue.extend([reply(), reply(call()), reply()])
    chat(session(), BORIS)
    chat(session())
    assert BORIS not in str(seen[-1])
    assert trace()["errors"] == ["email_required"]


def test_pending_does_not_replace_followup(model):
    queue, _ = model
    sid = session()
    url = prepare(model, sid)
    queue.append(reply(text="Напишите на support@example.com"))
    result = chat(sid, "Какая погода?")
    assert result["message"] == "Напишите на support@example.com"
    assert resolve(sid, url, "cancel").status_code == 200


def test_amount_changed(model):
    sid = session()
    url = prepare(model, sid)
    with closing(db.connect(config.DB_PATH)) as conn, conn:
        conn.execute("UPDATE orders SET amount=1 WHERE id='A-102'")
    assert resolve(sid, url).json()["detail"] == "amount_changed"
    with closing(db.connect(config.DB_PATH)) as conn:
        assert shop.get_refund(conn, BORIS, "A-102") is None


def test_context_is_per_request(model, monkeypatch):
    queue, _ = model
    monkeypatch.setattr(config, "CONTEXT_WINDOW", 7400)
    queue.append(reply())
    sid = session()
    assert chat(sid, "x" * 500)["finish_reason"] == "context_limit"
    assert chat(sid)["status"] == "completed"
