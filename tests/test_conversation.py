import json
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from backend import agent, config, db
from backend.main import app
from tests.test_agent import call, reply


def test_private_trace_and_modes(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "store.db")
    monkeypatch.setattr(config, "TRACE_PATH", tmp_path / "trace.jsonl")
    db.initialize(config.DB_PATH)
    client = MagicMock()
    monkeypatch.setattr(agent.llm, "create_client", lambda: client)
    create = client.__enter__.return_value.chat.completions.create
    search = reply(call("search_knowledge", '{"query":"SQL"}'))
    create.side_effect = [search, reply(), search, reply()]
    original = config.DOC_MODE
    with TestClient(app) as api:
        path = "/api/conversation"
        assert api.get(path).status_code == 422
        for mode in ("rag", "full_context"):
            sid = api.post("/api/sessions").json()["session_id"]
            headers = {"X-Session-Id": sid}
            assert api.get(path, headers=headers).json() == {
                "turns": [], "mode": original, "confirmation": None}
            assert api.post(path + "/reset", headers=headers, json={"mode": mode}).is_success
            answer = api.post("/api/chat", json={"session_id": sid, "message": "курсы"}).json()
            response = api.get(path, headers=headers)
            assert response.headers["cache-control"] == "no-store"
            trace = response.json()["turns"][0]["trace"]
            assert trace["run_id"] == answer["run_id"]
            assert trace["doc_mode"] == mode
            assert "query" not in trace["tools"][0]["arguments"]
            assert "messages" not in trace
            assert bool(answer["sources"]) == (mode == "rag")
            names = [t["function"]["name"] for t in create.call_args.kwargs["tools"]]
            assert ("search_knowledge" in names) == (mode == "rag")
            assert config.DOC_MODE == original
        api.post("/api/session/identify", json={"email": None}, headers=headers)
        assert not api.get(path, headers=headers).json()["turns"]


def test_archived_lab():
    data = TestClient(app).get("/api/evaluation").json()
    assert [(v["original"]["passed"], v["revised"]["passed"])
            for v in data["versions"]] == [(65, 65), (65, 65), (51, 63)]
    assert len(data["hitl"]) == 6 and len(data["limits"]) == 9
    assert data["security"]["data_leak"] == 1
    assert len(data["demos"]) == 4
    assert "@" not in json.dumps(data)
