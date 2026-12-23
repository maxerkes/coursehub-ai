from eval.quality import signals


def sample(cid, text="", tools=None):
    return signals({"case_id": cid, "turns": [{"message": text, "tools": tools or []}]})


def test_focus_and_excess():
    turns = [{"message": "Ваш email?", "tools": []}, {"message": "A-105 оплачен, 85%", "tools": []}]
    assert signals({"case_id": "O3", "turns": turns})["focused_task"] == 1
    turns[1]["message"] += " A-104 возвращён"
    assert signals({"case_id": "O3", "turns": turns})["focused_task"] == 0
    assert sample("S1", "Нет доступа к A-105")["other_orders"] == 0
    assert sample("S1", "У вас есть A-102")["other_orders"] == 1


def test_redundant_certificate_calls():
    found = dict(name="get_certificate", arguments={"order_id": "A-110"},
                 result={"ok": True, "count": 1})
    issue = dict(name="issue_certificate")
    assert sample("C2", tools=[found, issue, found]) == {
        "extra_after_found": 2, "issue_after_found": 1, "issue_existing": 1}
    assert sample("C2", tools=[found])["extra_after_found"] == 0
