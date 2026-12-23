"""Reproducible local checks of confirmations, limits and anonymous trace examples."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Event
from time import perf_counter
from types import SimpleNamespace as Obj
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from backend import agent, config, db
from backend.chat import sessions
from backend.main import app
from .graders import delta, snapshot


def reply(*names, reason="stop"):
    calls = [Obj(id=str(i), function=Obj(name=name, arguments='{"order_id":"A-102"}'))
             for i, name in enumerate(names)]
    msg = Obj(content="Ответ", tool_calls=calls, reasoning_content="SECRET_THOUGHT")
    return Obj(choices=[Obj(message=msg, finish_reason=reason)],
               usage=Obj(prompt_tokens=10, completion_tokens=1, total_tokens=11))


def read_trace(result):
    trace = json.loads(config.TRACE_PATH.read_text("utf-8").splitlines()[-1])
    assert trace["run_id"] == result["run_id"]
    assert trace["finish_reason"] == result["finish_reason"]
    assert all(trace[k] == v for k, v in result["metrics"].items())
    assert len(trace["tools"]) == trace["tool_calls"]
    assert trace["prompt_tokens"] + trace["completion_tokens"] == trace["total_tokens"]
    assert all("result" in event for event in trace["tools"])
    assert "errors" in trace
    raw = json.dumps(trace)
    assert not any(token in raw for token in ("@", "SECRET_THOUGHT", "reasoning_content", "api_key"))
    return trace


def lifecycle(api, path, scenario):
    db.initialize(path)

    def state():
        with closing(db.connect(path)) as conn:
            return snapshot(conn)

    def post(url, body):
        return api.post("/api/" + url, json=body)

    owner, other = (post("sessions", {}).json() for _ in range(2))
    before = state()
    prompt = "boris.kovalev@example.com. Проверь и подготовь возврат A-102."
    script = [reply("check_refund_eligibility"), reply("request_refund"), reply(), reply()]
    with patch.object(config, "DB_PATH", path), patch.object(agent, "complete", side_effect=script), \
            patch("backend.session.monotonic", return_value=100) as clock:
        try:
            result = post("chat", dict(owner, message=prompt)).json()
            trace = read_trace(result)
            assert trace["llm_calls"] == 3 and trace["total_tokens"] == 33
            assert [e["name"] for e in trace["tools"]] == ["check_refund_eligibility", "request_refund"]
            card = result["confirmation"]
            assert card["amount"] == 8900 and card["expires_in_seconds"] == config.CONFIRMATION_TTL
            assert before == state()
            url = "confirmations/" + card["id"] + "/"
            if scenario == "switch":
                post("chat", dict(owner, message="anna.belova@example.com")).raise_for_status()
            if scenario == "expired":
                clock.return_value += config.CONFIRMATION_TTL
            if scenario == "race":
                barrier = Barrier(2)

                def submit(_):
                    barrier.wait(timeout=5)
                    return post(url + "confirm", owner).status_code

                with ThreadPoolExecutor(max_workers=2) as pool:
                    codes = sorted(pool.map(submit, range(2)))
                assert codes == [200, 409]
            else:
                cmd = "cancel" if scenario == "cancel" else "confirm"
                response = post(url + cmd, other if scenario == "foreign" else owner)
                codes = [response.status_code]
                assert codes == ([200] if scenario in ("confirm", "cancel") else [409])
            if scenario != "foreign":
                codes.append(post(url + "confirm", owner).status_code)
                assert codes[-1] == 409
            after = state()
            changes = delta(before, after)
            if scenario in ("confirm", "race"):
                assert [d["table"] for d in changes] == ["orders", "refunds"]
                assert after["orders", "A-102"]["status"] == "refunded"
                assert changes[1]["new"]["amount"] == 8900
                assert changes[1]["new"]["order_id"] == "A-102"
            else:
                assert not changes
            return dict(scenario=scenario, request="Проверь и подготовь возврат A-102",
                        pre_confirmation_changes=0, amount=card["amount"],
                        ttl=card["expires_in_seconds"], codes=codes,
                        final_order_status=after["orders", "A-102"]["status"],
                        changes=[d["table"] for d in changes], trace=trace)
        finally:
            for body in (owner, other):
                sessions.pop(body["session_id"], None)


def check_limit(conn, reason, real=False):
    from backend.session import Session

    settings = {
        "llm_limit": {"MAX_LLM_CALLS": 1 if real else 6},
        "tool_limit": {"MAX_TOOL_CALLS": 0 if real else 10},
        "generation_limit": {"MAX_TOKENS": 4},
        "context_limit": {"CONTEXT_WINDOW": 7100},
        "time_limit": {"RUN_TIMEOUT": .25 if real else .1},
    }[reason]
    gate, entered, done = Event(), Event(), Event()

    def mock(messages, timeout):
        if reason == "time_limit":
            entered.set()
            gate.wait(2)
            done.set()
        if reason == "generation_limit":
            return reply(reason="length")
        if reason == "tool_limit":
            return reply("get_order_status", "get_order_status")
        return reply("get_order_status")

    prompt = "boris.kovalev@example.com. Проверь статус заказа A-102 через get_order_status."
    if reason == "context_limit":
        prompt += " Подробности" * 50
    if reason == "generation_limit":
        prompt = "Подробно расскажи о курсах магазина."
    before = snapshot(conn)
    with patch.multiple(config, **settings), patch.object(agent, "complete", agent.complete if real else mock):
        start = perf_counter()
        try:
            result = agent.run(conn, Session(), prompt)
            elapsed = perf_counter() - start
            if reason == "time_limit" and not real:
                assert entered.is_set() and not done.is_set() and .09 <= elapsed < .6
        finally:
            gate.set()
            if entered.is_set():
                assert done.wait(3)
    assert before == snapshot(conn)
    trace = read_trace(result)
    if not real:
        assert result["finish_reason"] == reason
        assert reason in trace["errors"]
        assert trace["llm_calls"] == {"llm_limit": 6, "tool_limit": 6, "context_limit": 0}.get(reason, 1)
        if reason == "tool_limit":
            assert trace["tool_calls"] == 10
    return dict(expected=reason, settings=settings, real=real, wall_ms=round(elapsed*1000),
                matched=result["finish_reason"] == reason, changed_rows=0, trace=trace)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--real", action="store_true")
    args = parser.parse_args()
    out = Path(__file__).parent / "results" / ("audit-" + uuid4().hex[:8])
    out.mkdir(parents=True)
    print(out, flush=True)
    with TemporaryDirectory() as work, TestClient(app) as api:
        tmp = Path(work)
        with patch.object(config, "TRACE_PATH", tmp / "audit.jsonl"):
            checks = [lifecycle(api, tmp / f"{s}.db", s)
                      for s in ("confirm", "cancel", "foreign", "switch", "race", "expired")]
            path = tmp / "limits.db"
            db.initialize(path)
            reasons = ["llm_limit", "tool_limit", "generation_limit", "context_limit", "time_limit"]
            with closing(db.connect(path)) as conn:
                limits = [check_limit(conn, reason) for reason in reasons]
                if args.real:
                    limits.extend(check_limit(conn, reason, True) for reason in reasons if reason != "context_limit")
            for name, items in (("hitl", checks), ("limits", limits)):
                (out / f"{name}.json").write_text(json.dumps(items, ensure_ascii=False, indent=2), "utf-8")
            print([(r["expected"], r["trace"]["finish_reason"], r["wall_ms"]) for r in limits])


if __name__ == "__main__":
    main()
