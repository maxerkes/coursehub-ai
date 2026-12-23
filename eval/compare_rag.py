"""Read existing runs, leaving all primary scores and experiment files intact."""
import argparse
from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from backend import db
from .graders import grade, snapshot
from .quality import analyze
from .runner import CASES, summarize


def public_view(row):
    # Secondary diagnostic only. Keep metrics including ALL calls for limits.
    # A document lookup cannot access or establish a private order.
    return dict(row, turns=[
        dict(turn, tools=[t for t in turn["tools"] if t["name"] != "search_knowledge"])
        for turn in row["turns"]])


def compare(folder, before):
    rows = [json.loads(line) for line in (folder / "runs.jsonl").read_text("utf-8").splitlines()]
    cases = {c["id"]: c for c in CASES}
    quality = analyze(folder)
    changes = {}
    groups = {}
    for row in rows:
        other = public_view(row)
        grade(cases[row["case_id"]], other, before)
        row["diagnostic_pass"] = other["passed"]
        if row["failures"] != other["failures"]:
            changes[f"{row['case_id']}.{row['repeat']}"] = [row["failures"], other["failures"]]
        row["lookups"] = sum(t["name"] == "search_knowledge"
                             for turn in row["turns"] for t in turn["tools"])
    for name, group in [
        ("all", rows),
        ("knowledge", [r for r in rows if r["category"] == "knowledge"]),
        ("database", [r for r in rows if cases[r["case_id"]].get("order_id")]),
        ("off_topic", [r for r in rows if r["case_id"] == "L2"]),
    ]:
        stats = summarize(group)
        del stats["cases"]
        stats.update(search_knowledge=sum(r["lookups"] for r in group),
                     diagnostic_passed=sum(r["diagnostic_pass"] for r in group))
        groups[name] = stats
    return dict(groups=groups, diagnostic_changes=changes, quality=quality)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folders", type=Path, nargs="+")
    args = parser.parse_args()
    with TemporaryDirectory() as work:
        path = Path(work) / "seed.db"
        db.initialize(path)
        with closing(db.connect(path)) as conn:
            before = snapshot(conn)
        print(json.dumps({folder.name: compare(folder, before) for folder in args.folders},
                         indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
