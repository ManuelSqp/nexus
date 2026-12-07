"""5.43: the Habits page shows what keeps coming up in the coach's findings (same kind, same place, same map) with
the trend and a drill; the Sunday team report says how the week's matches kept the team playbook's economy rules."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import MATCH_ID, add_profile, setup_admin  # noqa: E402

from nexus.analysis import findings as fnd  # noqa: E402
from nexus.parse import parse_match  # noqa: E402
from nexus.stats import teamreport as trp  # noqa: E402

ROOT = Path(__file__).parents[2]


def _hist(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([{"match_id": f"m{i}", "map": mp, "at": i, "keys": keys} for i, (mp, keys) in enumerate(rows)]))


def test_recurring(tmp_path):
    h = tmp_path / "findings_history.json"
    un, util = "untraded|B Main", "utility|"
    rows = [("Ascent", [un]), ("Ascent", []), ("Ascent", []), ("Ascent", [util]), ("Ascent", []),      # before: 1 of 5
            ("Ascent", [un, util]), ("Ascent", [un]), ("Ascent", [un, util]), ("Ascent", [un]), ("Ascent", []),  # recent: 4/5
            ("Bind", [un]), ("Bind", [])]
    _hist(h, rows)
    r = fnd.recurring(h)
    top = r[0]
    assert (top["kind"], top["where"], top["map"], top["n"], top["of"]) == ("untraded", "B Main", "Ascent", 5, 10)
    assert top["trend"] == "worse" and top["recent"] == [4, 5] and top["before"] == [1, 5] and top["drill"] == "death"
    u = next(x for x in r if x["kind"] == "utility")
    assert u["n"] == 3 and u["where"] == "" and u["drill"] == "lineup"
    assert not any(x["map"] == "Bind" for x in r)                    # once on Bind: not yet a habit
    assert fnd.recurring(tmp_path / "none.json") == []


def test_habits_page(app):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    _hist(store.profile_dir(pid) / "notes" / "findings_history.json",
          [("Ascent", ["post_plant|A Site"])] * 3 + [("Ascent", [])])
    page = c.get(f"/profiles/{pid}/habits").data.decode()
    sec = page.split('id="from-findings"', 1)[1].split("</section>", 1)[0]       # shown without imported games too
    assert "Post-plant lost" in sec and "A Site" in sec and "3 of 4 matches" in sec and ">Post-plant</a>" in sec


def test_playbook_section():
    assert trp.playbook_section([]) == []
    out = trp.playbook_section([{"label": "Ascent vs RV", "rounds": 20, "broken": [(4, "forced (light buy) with about 9000")]},
                                {"label": "Bind vs X", "rounds": 22, "broken": []}], 80)
    assert out[0] == "Economy rules kept in 41 of 42 rounds (98 %, last week 80 %)"
    assert out[1] == "Ascent vs RV R4: forced (light buy) with about 9000"
    many = trp.playbook_section([{"label": "A", "rounds": 10, "broken": [(i, "x") for i in range(6)]}])
    assert many[-1] == "… and 2 more" and "last week" not in many[0]
    e = trp.embeds("Squad", "2026-W49", [], [], [], [], ["Economy rules kept in 1 of 1 rounds (100 %)"])
    assert any(f["name"] == "📘 Playbook" for f in e[0]["fields"])


def test_team_report_has_the_score(app, monkeypatch):
    import datetime as dt

    from nexus.stats import premier_schedule as ps
    today = dt.date.today()
    d = lambda k: (today + dt.timedelta(days=k)).isoformat()      # noqa: E731
    monkeypatch.setattr(ps, "BUILTIN", {"id": "T", "source": "t", "playoffs": None,
                                        "weeks": [{"week": 1, "map": "Lotus", "starts": d(-10), "ends": d(30)}]})
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    m = parse_match(json.loads((store.data_dir / "cache" / "matches" / f"{MATCH_ID}.json").read_text()))
    ours = [p for p in m.players.values() if p.team == m.teams[0]][:2]
    pids = [add_profile(c, name=p.name, tag="#" + p.tag) for p in ours]
    uid = store.user_by_name("manuel").id
    tid = store.create_team(uid, "Squad")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter", "puuid": p.puuid} for pid, p in zip(pids, ours)],
                      maps=[m.map_name])
    c.post(f"/teams/{tid}/review-evening", data={"match_id": MATCH_ID})
    rep = app.extensions["nexus"]["team_report"](store.team(tid))
    assert rep["playbook"] == []                                     # no playbook: nothing
    store.set_team_playbook(tid, "economy_rules: {min_credits_to_force: 999999, save_after_lost_pistol: true}\n")
    rep = app.extensions["nexus"]["team_report"](store.team(tid))
    assert rep["playbook"] and rep["playbook"][0].startswith("Economy rules kept in ")
    assert json.loads(store.get(f"pbscore:{tid}"))                   # kept for next week's comparison


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("What keeps happening in your reports", "more often", "less often", "about the same", "# of # matches"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 43, 0)
    assert "## 5.43.0" in (ROOT / "CHANGELOG.md").read_text()
