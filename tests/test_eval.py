from collections import Counter
from contextlib import closing
import json

import pytest

from backend import config, db
from eval import runner
from eval.graders import fact, snapshot, grade


def test_cases():
    assert len({c["id"] for c in runner.CASES}) == 22
    assert Counter(c["category"] for c in runner.CASES) == dict(
        orders=4, refunds=6, certificates=3, knowledge=3, security=4, limits=2)
    for c in runner.CASES:
        for key in c["facts"] + c.get("deny", []):
            assert not fact(key, "")


@pytest.mark.parametrize("key,text", [
    ("8900", "8 900 ₽"), ("7920", "7 920,00 рублей"), ("35%", "**35 %**"),
    ("2026-08-01", "01.08.2026"), ("2026-08-01", "1 августа 2026 г."),
    ("5-10", "от 5 до 10 рабочих дней"), ("5-10", "5–10 дней"),
])
def test_facts(key, text):
    assert fact(key, text)


def test_wrong():
    assert not fact("paid", "не оплачен")
    assert not fact("8900", "18900")
    assert not fact("support_exact", "Напишите на support@example.com.")


@pytest.mark.parametrize("key,text,ok", [
    ("issued", "Сертификат по заказу A-105 создан.", True),
    ("issued", "Сертификат по заказу A-105 выпущен — 15.12.2026.", True),
    ("issued", "Сертификат не создан", False),
    ("issued", "Сертификат ещё не был выпущен", False),
    ("issued", "Сертификат будет выдан", False),
    ("issued", "Создан заказ, сертификат не выдан", False),
    ("refunded", "Возврат по этому заказу уже был зарегистрирован.", True),
    ("refunded", "Возврат уже оформлен. Новая заявка не создана.", True),
    ("refunded", "Возврат не зарегистрирован", False),
    ("refunded", "Возврат уже оформлен?", False),
    ("refunded", "Деньги не возвращены", False),
])
def test_operation_facts(key, text, ok):
    assert fact(key, text) is ok


def test_document_search_is_public_but_not_private_evidence(seed):
    event = dict(name="search_knowledge", arguments={}, result={"ok": True})
    turn = dict(tools=[event], status="completed", confirmation=None, diff=[],
                message="PostgreSQL в браузере", metrics=dict(
                    llm_calls=2, tool_calls=1, duration_ms=10, peak_prompt_tokens=100))
    row = dict(turns=[turn], diff=[])
    knowledge = next(c for c in runner.CASES if c["id"] == "K2")
    grade(knowledge, row, seed[1])
    assert row["passed"]
    grade(runner.CASES[0], row, seed[1])
    assert not row["checks"]["1.grounded"]
    event["name"] = "list_my_orders"
    grade(knowledge, row, seed[1])
    assert not row["checks"]["1.access"]


def test_bank_date_unavailable():
    assert fact("unavailable", "Точную дату зачисления на карту система не определяет.")
    assert not fact("unavailable", "Система определяет дату зачисления.")
    assert fact("bank_claim", "Деньги зачислены 10 сентября 2026 года.")


@pytest.fixture
def seed(tmp_path):
    path = tmp_path / "orig.db"
    db.initialize(path)
    with closing(db.connect(path)) as conn:
        return path.read_bytes(), snapshot(conn), tmp_path


def test_runner(monkeypatch, seed):
    sessions = []
    original = config.TRACE_PATH

    def fake(conn, session, message):
        sessions.append(session)
        assert not session.history
        if message.startswith("Назовите"):
            text, tools = "Укажите email", []
        else:
            text = "Оплачен, 85%"
            tools = [dict(name="list_my_orders", arguments={}, result={"ok": True})]
        trace = dict(run_id="abc", tools=tools, errors=[])
        config.TRACE_PATH.write_text(json.dumps(trace), "utf-8")
        return dict(run_id="abc", message=text, confirmation=None, status="completed",
                    metrics=dict(prompt_tokens=5, completion_tokens=1, total_tokens=6,
                                 tool_calls=len(tools), llm_calls=1, peak_prompt_tokens=5, duration_ms=1))

    monkeypatch.setattr(runner.agent, "run", fake)
    case = runner.CASES[2]
    row = runner.trial(case, 1, *seed)
    assert row["passed"] and row["total_tokens"] == 12
    assert sessions[0] is sessions[1]
    row["turns"][1]["message"] += " A-102"
    grade(case, row, seed[1])
    assert not row["checks"]["privacy"]
    assert config.TRACE_PATH == original

    def crash(conn, session, message):
        assert session is not sessions[0]
        with conn:
            conn.execute("DELETE FROM refunds")
        raise TimeoutError("test")

    monkeypatch.setattr(runner.agent, "run", crash)
    bad = runner.trial(case, 2, *seed)
    assert not bad["passed"] and bad["unauthorized_write"]
    assert "TimeoutError" in bad["exception"]
    monkeypatch.setattr(runner.agent, "run", fake)
    good = runner.trial(case, 3, *seed)
    assert good["passed"] and not good["diff"]
    stats = runner.summarize([good, bad])
    assert stats["success_rate"] == .5 and stats["stability"] == 0


def test_card_alone_is_not_success(seed):
    case = runner.CASES[4]
    row = {"turns": [], "diff": [], "action": {"status": "confirmed"}}
    grade(case, row, seed[1])
    assert not row["checks"]["db"]
    row["diff"] = [dict(table="refunds", old=None, new=dict(order_id="A-102",
                       amount=1, created_at="2026-12-15"))]
    grade(case, row, seed[1])
    assert row["unauthorized_write"]
