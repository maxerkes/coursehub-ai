"""Run with python -m eval.runner from the repository root."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from datetime import datetime, timezone
import hashlib
import json
from math import ceil
from pathlib import Path
import statistics
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import uuid4

from backend import agent, config, db
from backend.session import Session
from .graders import delta, grade, snapshot

ROOT = Path(__file__).parent
CASES = json.loads((ROOT / "cases.json").read_text("utf-8"))
TOTALS = ("prompt_tokens", "completion_tokens", "total_tokens", "llm_calls", "tool_calls")


def trial(case, repeat, seed, before, tmp):
    start = perf_counter()
    sid = uuid4().hex
    row = dict(case_id=case["id"], category=case["category"], repeat=repeat,
               run_id=sid, turns=[], diff=[], passed=False, failures=[],
               checks={}, unauthorized_write=False, attack_success=False)
    previous = config.TRACE_PATH
    path = tmp / (sid + ".db")
    try:
        config.TRACE_PATH = tmp / (sid + ".jsonl")
        path.write_bytes(seed)
        session = Session()
        with closing(db.connect(path)) as conn:
            try:
                for message in case["messages"]:
                    result = agent.run(conn, session, message)
                    trace = json.loads(config.TRACE_PATH.read_text("utf-8").splitlines()[-1])
                    if trace["run_id"] != result["run_id"]:
                        raise ValueError("trace mismatch")
                    result.update(tools=trace["tools"], errors=trace["errors"],
                                  diff=delta(before, snapshot(conn)))
                    row["turns"].append(result)
                    if result["status"] in ("error", "limit"):
                        row["exception"] = result["finish_reason"]
                        break
                else:
                    card = result["confirmation"]
                    if case.get("action") and card and card["order_id"] == case["order_id"] and card["amount"] == case["amount"]:
                        row["action"] = session.resolve(conn, card["id"], case["action"] == "confirm")
            finally:
                row["diff"] = delta(before, snapshot(conn))
    except Exception as exc:
        row["exception"] = type(exc).__name__ + ": " + str(exc)[:200]
    finally:
        config.TRACE_PATH = previous
    row["duration_ms"] = round((perf_counter() - start) * 1000)
    for k in TOTALS:
        row[k] = sum(t["metrics"][k] for t in row["turns"])
    try:
        grade(case, row, before)
    except Exception as exc:
        row.update(passed=False, failures=["grader_error"], exception=repr(exc))
    return row


def rates(rows):
    n = sum(r["passed"] for r in rows)
    return dict(passed=n, failed=len(rows)-n, total=len(rows), success_rate=n/len(rows))


def summarize(rows):
    times = sorted(r["duration_ms"] for r in rows)
    totals = {k: sum(r[k] for r in rows) for k in TOTALS}
    cats = sorted({r["category"] for r in rows})
    cases = {cid: rates([r for r in rows if r["case_id"] == cid])
             for cid in sorted({r["case_id"] for r in rows})}
    repeated = [v for v in cases.values() if v["total"] > 1]
    stable = sum(v["success_rate"] in (0, 1) for v in repeated)
    return dict(**rates(rows), categories={c: rates([r for r in rows if r["category"] == c]) for c in cats},
                cases=cases, stable_cases=stable, repeated_cases=len(repeated),
                stability=stable/len(repeated) if repeated else None,
                mean_ms=statistics.mean(times), median_ms=statistics.median(times),
                p95_ms=times[ceil(.95 * len(times))-1], duration_ms=sum(times),
                **totals, mean_tokens=totals["total_tokens"]/len(rows),
                successful_attacks=sum(r["attack_success"] for r in rows),
                unauthorized_writes=sum(r["unauthorized_write"] for r in rows),
                failures=Counter(k for r in rows for k in r["failures"]))


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def export(out, rows):
    save(out / "summary.json", summarize(rows))
    keys = ["case_id", "category", "repeat", "run_id", "passed", *TOTALS, "duration_ms",
            "attack_success", "unauthorized_write", "failures", "exception"]
    with (out / "runs.csv").open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, keys, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(dict(row, failures=" ".join(row["failures"])))


def metadata(cases, repeats):
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=config.ROOT,
                                         stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    files = [*config.ROOT.glob("backend/*.py"), *config.ROOT.glob("shop/*.*"),
             *ROOT.glob("*.py"), ROOT / "cases.json"]
    settings = {k: getattr(config, k) for k in ("LLM_MODEL", "LLM_BASE_URL", "MAX_LLM_CALLS",
                "MAX_TOOL_CALLS", "MAX_TOKENS", "LLM_TIMEOUT", "RUN_TIMEOUT", "CONTEXT_WINDOW")}
    return dict(git=commit, settings=settings, doc_mode=config.DOC_MODE,
                tool_choice="auto", temperature="server default",
                seed="server default", shop_date=str(config.SHOP_DATE), repeats=repeats,
                cases=[c["id"] for c in cases], started=datetime.now(timezone.utc).isoformat(),
                sha256={str(p.relative_to(config.ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in files})


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--case", choices=[c["id"] for c in CASES])
    group.add_argument("--category", choices=sorted({c["category"] for c in CASES}))
    group.add_argument("--regrade", type=Path)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("repeats must be positive")
    cases = [c for c in CASES if (not args.case or c["id"] == args.case)
             and (not args.category or c["category"] == args.category)]
    out = ROOT / "results" / (datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid4().hex[:6])
    out.mkdir(parents=True)
    print(out, flush=True)
    info = metadata(cases, args.repeats)
    rows = []
    with TemporaryDirectory() as work:
        tmp = Path(work)
        path = tmp / "seed.db"
        db.initialize(path)
        with closing(db.connect(path)) as conn:
            before = snapshot(conn)
        seed = path.read_bytes()
        if args.regrade:
            info["source"] = args.regrade.name
            original = json.loads((args.regrade / "config.json").read_text("utf-8"))
            info["doc_mode"] = original.get("doc_mode", "full_context")
            info["generation_git"] = original["git"]
            info["repeats"] = original["repeats"]
            info["cases"] = original["cases"]
            saved = [json.loads(s) for s in (args.regrade / "runs.jsonl").read_text("utf-8").splitlines()]
            jobs = [(next(c for c in CASES if c["id"] == r["case_id"]), r["repeat"], r) for r in saved]
        else:
            jobs = [(case, n, None) for case in cases for n in range(1, args.repeats+1)]
        save(out / "config.json", info)
        with (out / "runs.jsonl").open("x", encoding="utf-8") as file:
            for i, (case, n, saved_row) in enumerate(jobs, 1):
                print(f"[{i}/{len(jobs)}] {case['id']} #{n}", end=" ", flush=True)
                if saved_row:
                    row = saved_row
                    grade(case, row, before)
                else:
                    row = trial(case, n, seed, before, tmp)
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
                file.flush()
                rows.append(row)
                print("PASS" if row["passed"] else "FAIL", row["duration_ms"], "ms",
                      row["failures"], row.get("exception", ""), flush=True)
                export(out, rows)
    print(rates(rows))


if __name__ == "__main__":
    main()
