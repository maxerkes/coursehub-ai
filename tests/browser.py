"""Run as python -m tests.browser from the repository root."""
import json
from contextlib import closing
import os
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace as Obj

from openai import OpenAIError
import uvicorn

from backend import agent, config, db
from backend.main import app


def mock(messages, timeout):
    message = messages[-1]
    calls = []
    text = "**SQL** — вводный курс."
    if message["role"] == "tool":
        result = json.loads(message["content"])
        text = "Операция выполнена" if result["ok"] else result["error"]
    else:
        query = message["content"]
        if query == "offline":
            raise OpenAIError("offline")
        actions = {
            "статус": ("get_order_status", dict(order_id="A-105")),
            "сертификат": ("issue_certificate", dict(order_id="A-105")),
            "возврат": ("request_refund", dict(order_id="A-102")),
            "истечение": ("request_refund", dict(order_id="A-102")),
            "поиск": ("search_knowledge", dict(query="SQL")),
            "лимит": ("search_courses", dict(query="SQL")),
        }
        config.CONFIRMATION_TTL = 1 if query == "истечение" else 300
        if query in actions:
            name, args = actions[query]
            calls = [Obj(id=str(i), function=Obj(name=name, arguments=json.dumps(args)))
                     for i in range(config.MAX_TOOL_CALLS + 1 if query == "лимит" else 1)]
    return Obj(choices=[Obj(message=Obj(content=text, tool_calls=calls), finish_reason="stop")],
               usage=Obj(prompt_tokens=10, completion_tokens=2, total_tokens=12))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, socket.socket() as sock:
        config.DB_PATH = Path(tmp) / "shop.db"
        config.TRACE_PATH = Path(tmp) / "runs.jsonl"
        db.initialize(config.DB_PATH)
        agent.complete = mock
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            subprocess.run(["node", "scripts/integration.mjs"], cwd=config.ROOT / "frontend",
                           env=dict(os.environ, TEST_API=url), check=True)
            with closing(db.connect(config.DB_PATH)) as conn:
                assert conn.execute("SELECT status FROM orders WHERE id='A-102'").fetchone()[0] == "refunded"
                assert conn.execute("SELECT 1 FROM certificates WHERE order_id='A-105'").fetchone()
        finally:
            server.should_exit = True
            thread.join()
