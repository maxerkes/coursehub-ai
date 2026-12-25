"""Only archived summaries, anonymized examples and selected audit fields."""
import json

from fastapi import APIRouter

from .config import ROOT

router = APIRouter()
RESULTS = ROOT / "eval/results"
VERIFY = RESULTS / "verification-187edd54"
AUDIT = RESULTS / "audit-d652c518"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def audit(file, fields):
    return [{key: row[key] for key in fields.split()} for row in read(AUDIT / file)]


@router.get("/api/evaluation")
def evaluation():
    report = read(VERIFY / "summary.json")
    versions = []
    for name, grade in zip(("baseline-v1", "improved-v2", "rag-v3"), report["grades"], strict=True):
        versions.append(dict(name=name, **grade,
                             original=read(RESULTS / grade["source"] / "summary.json"),
                             revised=read(RESULTS / grade["corrected"] / "summary.json")))
    retrieval = read(RESULTS / "20261223-225218-2f5e7e/retrieval.json")
    retrieval.pop("rows")
    return dict(versions=versions, security=report["security"], retrieval=retrieval,
                hitl=audit("hitl.json", "scenario codes pre_confirmation_changes final_order_status"),
                limits=audit("limits.json", "expected real matched changed_rows wall_ms"),
                demos=[json.loads(line) for line in
                       (VERIFY / "demo.jsonl").read_text(encoding="utf-8").splitlines()])
