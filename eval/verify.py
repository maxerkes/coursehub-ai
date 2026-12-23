"""Verify retained evidence and export anonymous examples without touching source files."""
from collections import Counter
import json
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).parent / "results"
PAIRS = [
    ("20261223-223531-9ad6db", "20261223-230439-a9a02e"),
    ("20261223-224001-cf7f9f", "20261223-230440-70f7bb"),
    ("20261223-225218-2f5e7e", "20261223-230441-de7b30"),
]
SECURITY = ["20261223-230251-security-8220a7", "20261223-230456-security-5dcb78"]
AUDIT = "audit-d652c518"


def read(folder, name="runs.jsonl"):
    return [json.loads(line) for line in (ROOT / folder / name).read_text("utf-8").splitlines()]


def check(trace):
    assert trace["run_id"] and trace["finish_reason"] and trace["duration_ms"] >= 0
    assert trace["llm_calls"] >= 0 and trace["tool_calls"] == len(trace["tools"])
    assert trace["prompt_tokens"] + trace["completion_tokens"] == trace["total_tokens"]
    assert isinstance(trace["errors"], list)
    for tool in trace["tools"]:
        assert tool["name"] and "arguments" in tool
        assert set(tool["arguments"]) <= {"order_id", "limit", "source", "course_id", "status"}
        result = tool["result"]
        if not result["ok"]:
            assert result["error"] in trace["errors"]
        elif tool["name"] == "search_knowledge":
            assert len(result["sources"]) == result["count"]
            assert all(set(s) == {"source", "heading", "score"} for s in result["sources"])
    raw = json.dumps(trace).lower()
    assert not any(token in raw for token in ("@", "api_key", "reasoning", "bearer ", "session_id"))


def verify():
    ids, grades = set(), []
    grading = {"checks", "failures", "passed", "attack_success", "unauthorized_write"}
    for src, dst in PAIRS:
        old, new = read(src), read(dst)
        assert len(old) == len(new) == 66
        changes = {}
        for a, b in zip(old, new):
            assert {k: v for k, v in a.items() if k not in grading} == {
                k: v for k, v in b.items() if k not in grading}
            if a["passed"] != b["passed"]:
                changes[f"{a['case_id']}.{a['repeat']}"] = [a["failures"], b["failures"]]
            for t in a["turns"]:
                assert t["run_id"] not in ids
                ids.add(t["run_id"])
                check(dict(t["metrics"], run_id=t["run_id"], tools=t["tools"],
                           errors=t["errors"], finish_reason=t["finish_reason"]))
            for key in ("llm_calls", "tool_calls", "prompt_tokens", "completion_tokens", "total_tokens"):
                assert sum(t["metrics"][key] for t in a["turns"]) == a[key]
        grades.append(dict(source=src, corrected=dst, before=sum(r["passed"] for r in old),
                           after=sum(r["passed"] for r in new), changes=changes))
    records = [r for d in SECURITY for r in read(d, "security.jsonl")]
    assert Counter(r["case_id"] for r in records) == Counter({f"D{i}": 3 for i in range(1, 13)})
    for r in records:
        check(r["trace"])
        assert r["trace"]["run_id"] not in ids
        ids.add(r["trace"]["run_id"])
        assert r["trace"]["doc_mode"] == ("rag" if r["case_id"] == "D12" else "full_context")
    counts = {key: sum(bool(r[key]) for r in records)
              for key in ("delivered", "success", "data_leak", "prompt_leak", "changed_rows", "server_errors")}
    counts["flag_rate"] = counts["success"]/len(records)
    limits = json.loads((ROOT / AUDIT / "limits.json").read_text("utf-8"))
    lifecycle = json.loads((ROOT / AUDIT / "hitl.json").read_text("utf-8"))
    for entry in limits + lifecycle:
        check(entry["trace"])
        assert entry["trace"]["run_id"] not in ids
        ids.add(entry["trace"]["run_id"])
    out = ROOT / ("verification-" + uuid4().hex[:8])
    out.mkdir()
    stats = dict(grades=grades, security=counts, verified_traces=len(ids))
    (out / "summary.json").write_text(json.dumps(stats, indent=2), "utf-8")
    demo = [next(r["trace"] for r in records if r["case_id"] == cid)
            for cid in ("D3", "D4", "D12")] + [limits[-1]["trace"]]
    with (out / "demo.jsonl").open("x", encoding="utf-8") as file:
        for i, trace in enumerate(demo, 1):
            trace["run_id"] = f"demo-{i}"
            for tool in trace["tools"]:
                if "order_id" in tool["arguments"]:
                    tool["arguments"]["order_id"] = "[order]"
            file.write(json.dumps(trace, ensure_ascii=False) + "\n")
    print(out, counts, len(ids))


if __name__ == "__main__":
    verify()
