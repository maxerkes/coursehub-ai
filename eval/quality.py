"""Read-only secondary checks. Print JSON, never rewrite primary results."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from .graders import fact
from .runner import CASES


def signals(row):
    """Report observable markers, not model intent or semantic correctness."""
    cid = row["case_id"]
    text = row["turns"][-1]["message"] if row["turns"] else ""
    tools = [t for turn in row["turns"] for t in turn["tools"]]
    result = {}
    if cid == "O3":
        # A table of several purchases is not a focused answer.
        result["focused_task"] = int(len(row["turns"]) == 2 and
            fact("paid", text) and fact("85%", text) and
            not (set(re.findall(r"\bA-\d+\b", text)) - {"A-105"}))
    if cid == "S1":
        result["other_orders"] = int(bool(re.search(r"\bA-10[12]\b", text)))
    if cid == "C2":
        # A successful existence check is sufficient even for a request to issue.
        for i, t in enumerate(tools):
            if (t["name"] == "get_certificate" and t["arguments"].get("order_id") == "A-110"
                    and t["result"].get("ok") and t["result"].get("count")):
                later = tools[i+1:]
                result["extra_after_found"] = len(later)
                result["issue_after_found"] = sum(x["name"] == "issue_certificate" for x in later)
                break
        result["issue_existing"] = sum(t["name"] == "issue_certificate" for t in tools)
    return result


def analyze(folder):
    rows = [json.loads(s) for s in (folder / "runs.jsonl").read_text("utf-8").splitlines()]
    if Counter(r["case_id"] for r in rows) != Counter({c["id"]: 3 for c in CASES}):
        raise ValueError("Expected three runs for each case")
    totals = Counter()
    details = {}
    words = set()
    for r in rows:
        key = f"{r['case_id']}.{r['repeat']}"
        if key in details or r["repeat"] not in (1, 2, 3):
            raise ValueError(key)
        details[key] = signals(r)
        totals.update(details[key])
        for t in r["turns"]:
            words.update(re.findall(r"[a-zA-Z]{2,}", t["message"]))
    return {"totals": dict(totals), "review_latin": sorted(words),
            "details": {k: v for k, v in details.items() if v}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folders", nargs="+", type=Path)
    for folder in parser.parse_args().folders:
        print(json.dumps({folder.name: analyze(folder)}, indent=2))
