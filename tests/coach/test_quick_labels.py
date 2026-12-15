"""One click in the report marks what cost a lost round; it becomes a quality label (`nexus eval` counts it)."""
import json

from helpers import setup_admin
from test_findings import _run_with_model


def test_mark_and_unmark_a_round(app, monkeypatch):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    store.set("coach_engine", "findings")
    j, _ = _run_with_model(app, c, monkeypatch, lambda n: {"headline": "h", "issues": []})
    rep = json.loads(open(j.json_path).read())
    lost = next(r["number"] for r in rep["rounds"] if not (r.get("team_facts") or {}).get("won"))

    page = c.get(f"/jobs/{j.id}/report").data.decode()
    assert "report_labels.js" in page and f"/jobs/{j.id}/labels/round" in page and '"labels": {}' in page

    url = f"/jobs/{j.id}/labels/round"
    assert c.post(url, json={"round": lost, "kind": "untraded"}).get_json() == {"ok": True, "labels": 1}
    assert c.post(url, json={"round": lost, "kind": "opening"}).get_json()["labels"] == 1      # replaced, not added
    saved = store.quality_labels(j.match_id)[0]["labels"]
    assert saved == [{"rounds": [lost], "kind": "opening", "text": "First death of the round"}]
    assert f'"{lost}": "opening"' in c.get(f"/jobs/{j.id}/report").data.decode()

    # a label written on the label page for several rounds stays when a round is unmarked
    other = lost + 1
    c.post(f"/jobs/{j.id}/labels", data={"labels": f"{lost}, {other}: other: comms\n{lost}: opening: x"})
    c.post(url, json={"round": lost, "kind": ""})
    assert [lab["rounds"] for lab in store.quality_labels(j.match_id)[0]["labels"]] == [[lost, other]]

    assert c.post(url, json={"round": 999, "kind": "untraded"}).status_code == 400              # no such round
    assert c.post(url, json={"round": lost, "kind": "nonsense"}).status_code == 400
    assert c.post(url, json={"kind": "untraded"}).status_code == 400
