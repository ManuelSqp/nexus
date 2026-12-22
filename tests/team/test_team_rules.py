"""5.150.0: the team's rulebook (stats/teamrules.py): suggested, taken in, agreed to, and checked by the coach."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import setup_admin  # noqa: E402

from nexus import demo  # noqa: E402
from nexus.coach.engine import load_playbooks, playbook_for  # noqa: E402
from nexus.stats import teamrules as tr  # noqa: E402

H = {"Origin": "http://localhost"}


def test_a_changed_rule_needs_everyone_again():
    r = tr.new("rounds", "  Nobody  peeks alone. ", "me", 1, True)
    assert r["text"] == "Nobody peeks alone." and tr.new("nope", "x", "me", 1, True) is None and tr.new("comms", " ", "me", 1, True) is None
    r["ok"] += [2]
    v = tr.view([r], 3, {1: "A", 2: "B", 3: "C"})
    assert v["todo"] == 1 and v["groups"][0][1][0]["missing"] == ["C"] and v["groups"][0][1][0]["yes"] == ["A", "B"]
    assert not tr.change(r, "Nobody peeks alone.", 1) and tr.change(r, "Nobody peeks alone when we're up.", 1) and r["ok"] == [1]
    assert tr.view([r], 9, {1: "A"})["todo"] == 0                                      # someone who isn't in the team


def test_page_home_and_coach(app):
    c = setup_admin(app)
    ext = app.extensions["nexus"]
    store = ext["store"]
    tid = demo.create(store, ext["stats"], store.user_by_name("manuel").id, seed=1)
    t = store.team(tid)
    url = f"/teams/{tid}/rules"
    assert "Show me examples" in c.get(url).get_data(as_text=True)
    c.post(url, data={"act": "examples"}, headers=H)
    path = store.data_dir / "teams" / str(tid) / "rules.json"
    import json
    rules = json.loads(path.read_text())
    assert len(rules) == len(tr.EXAMPLES) and not any(r["in"] for r in rules)
    rid = next(r["id"] for r in rules if r["cat"] == "rounds")
    c.post(url, data={"act": "accept", "id": rid}, headers=H)
    c.post(url, data={"act": "agree", "id": rid}, headers=H)                           # taken back
    assert ext["rules_todo"](store.team(tid), t.owner_id) == 1 and "1 team rule" in c.get("/").get_data(as_text=True)
    c.post(url, data={"act": "agree_all"}, headers=H)
    assert ext["rules_todo"](store.team(tid), t.owner_id) == 0
    p = store.profile(t.member_list[0]["pid"])
    assert "Team rules" not in playbook_for(store.build_config(p))
    c.post(url, data={"act": "coach", "id": rid}, headers=H)
    assert "Nobody peeks alone when we're a player up." in playbook_for(store.build_config(p))      # also without a playbook
    store.set_team_playbook(tid, "principles: ['trade']")
    assert "trade" in playbook_for(store.build_config(p)) and "Team rules" in load_playbooks(None, store.team_playbook_path(tid), "Haven")
    c.post(url, data={"act": "remove", "id": rid}, headers=H)
    assert "Team rules" not in playbook_for(store.build_config(p))
    other = next(r["id"] for r in rules if r["cat"] == "together")
    assert c.post(url, data={"act": "coach", "id": other}, headers=H).status_code == 400
    assert c.post(url, data={"act": "agree", "id": "nope"}, headers=H).status_code == 404
