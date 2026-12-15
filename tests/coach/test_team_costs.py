"""What cost rounds across the team (analysis/findings.py: team_costs) and its card on the team overview."""
import json
import time

from nexus.analysis import findings as fnd

DAY = 86400


def entry(mid, days_ago, rounds, counts, now):
    return {"match_id": mid, "at": int(now - days_ago * DAY), "keys": [], "counts": counts, "rounds": rounds}


def write(path, entries):
    path.write_text(json.dumps(entries))
    return path


def test_team_costs(tmp_path):
    now = time.time()
    a = write(tmp_path / "a.json", [entry("m1", 1, 24, {"untraded": 6, "opening": 2}, now),
                                    entry("old", 40, 24, {"untraded": 24}, now)])          # older than 30 days
    b = write(tmp_path / "b.json", [entry("m2", 2, 12, {"untraded": 1, "buy": 2}, now)])
    t = fnd.team_costs({"Ana": a, "Ben": b, "Cid": tmp_path / "none.json"}, now)
    assert [m["matches"] for m in t["members"]] == [1, 1, 0]
    rows = {r["kind"]: r for r in t["rows"]}
    assert rows["untraded"]["team"] == round(7 * 24 / 36, 1)                 # 7 in 36 rounds -> 4.7
    assert rows["untraded"]["by"] == {"Ana": 6.0, "Ben": 2.0, "Cid": None} and rows["untraded"]["worst"] == "Ana"
    assert rows["buy"]["by"]["Ana"] == 0.0 and rows["buy"]["worst"] == "Ben"
    assert t["rows"][0]["kind"] == "untraded"
    assert fnd.team_costs({"Cid": tmp_path / "none.json"}, now) is None


def test_overview_shows_it(app):
    from helpers import add_profile, setup_admin
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = add_profile(c)
    tid = store.create_team(store.user_by_name("manuel").id, "Squad")
    store.update_team(tid, members=[{"pid": me, "kind": "starter"}], maps=["Testmap"])
    notes = store.profile_dir(me) / "notes"
    notes.mkdir(parents=True, exist_ok=True)
    write(notes / "findings_history.json", [entry("m1", 1, 24, {"untraded": 6}, time.time())])
    page = c.get(f"/teams/{tid}/overview").data.decode()
    assert 'id="team-costs"' in page and "What cost our rounds" in page and "Died untraded" in page and "6.0" in page
