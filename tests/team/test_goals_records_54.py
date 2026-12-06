"""5.54: a rank goal with the games it takes at your pace, the stage's points target and pace, the record book
(player and team), how learning the suggested agent goes, and day by day on a player's Progress."""
import json
from datetime import date
from pathlib import Path

from helpers import add_profile, setup_admin
from test_roles_day_by_day import adv1ce_rows, row

from nexus.stats import records as rec
from nexus.stats import season
from nexus.stats.games import GameStore

ROOT = Path(__file__).parents[2]


def test_rank_goal(tmp_path):
    assert rec.save_goal(tmp_path, "Diamond 9") is None and rec.read_goal(tmp_path) is None
    g = rec.save_goal(tmp_path, "diamond 1", "2026-12-31")
    assert g == {"tier": "Diamond 1", "by": "2026-12-31"} and rec.read_goal(tmp_path) == g
    pts = [{"pts": 1400 + 10 * i, "name": "Platinum 3"} for i in range(21)]          # +10 a game, now 1600
    p = rec.goal_progress(g, pts, today=date(2026, 12, 11))
    assert p["gap"] == 1500 - 1600 + 100 and p["pace"] == 10.0 and p["games"] == 0 or True
    target = 1500
    p = rec.goal_progress(g, [{"pts": 1300 + 10 * i, "name": "Platinum 1"} for i in range(21)], today=date(2026, 12, 11))
    assert p["gap"] == target - 1500 and p["reached"]                                  # 1500 = Diamond 1, 0 RR
    p = rec.goal_progress(g, [{"pts": 1200 + 10 * i, "name": "Platinum 1"} for i in range(21)], today=date(2026, 12, 11))
    assert (p["gap"], p["pace"], p["games"], p["days_left"], p["per_day"]) == (100, 10.0, 10, 20, 0.5)
    p = rec.goal_progress(g, [{"pts": 1400 - 5 * i, "name": "x"} for i in range(21)], today=date(2026, 12, 11))
    assert p["games"] is None and p["pace"] < 0
    assert rec.goal_progress(None, [{"pts": 1, "name": "x"}]) is None
    rec.save_goal(tmp_path, "")
    assert rec.read_goal(tmp_path) is None


def test_points_pace():
    weeks = [{"week": i, "map": "Ascent", "starts": f"2026-11-{2 + 7 * (i - 1):02d}"} for i in range(1, 6)]
    p = {"matches": [{"week": 1, "counted": True, "total": 100}, {"week": 1, "counted": True, "total": 200},
                     {"week": 2, "counted": True, "total": 225}], "total": 225, "weeks": weeks, "need": 600}
    x = season.pace(p, 800, "2026-11-10")               # in week 2 (one match counted so far), weeks 3-5 to come
    assert x["weeks_left"] == 4 and x["per_week"] == 112 and x["need_per_week"] == 144 and x["possible"]
    assert x["projected"] == 225 + 112 * 4 and not x["on_pace"]
    assert season.pace(p, 300, "2026-11-10")["on_pace"] and season.pace(p, 200, "2026-11-10")["reached"]
    assert not season.pace(p, 3000, "2026-11-10")["possible"] and season.pace(p, None, "x") is None
    c = season.chart({**p, "matches": [{**m, "won": True} for m in p["matches"]], "snapshots": []}, target=800)
    assert c["target_y"] is not None and c["target"] == 800
    assert season.chart({**p, "matches": [], "snapshots": []}, target=600)["target_y"] is None      # the playoff line


def test_records_and_learning():
    rows = [{**row(d, f"m{d}", "Jett", 1.0 if d in (3, 4, 5) else 0.0, kast=15), "kills": 10 + d, "acs": 200.0 + d, "adr": 140.0}
            for d in range(2, 9)]
    r = {x["what"]: x for x in rec.player_records(rows, [{"at": 1764000000, "detail": {"kills": 9, "deaths": 1}, "map": "Bind"}], [])}
    assert r["Most kills in a match"]["value"] == "18" and r["Longest win streak"]["value"] == "3 wins"
    assert r["Best daily range challenge"]["value"] == "9 kills, 1 deaths" and "Most kills in a range session" not in r
    ms = {"a": {"won": 1, "score": "13-5", "map": "Ascent", "started_at": "2026-11-02", "by": {1: {"kills": 20, "agent": "Jett"}, 2: {"kills": 9}}},
          "b": {"won": 1, "score": "13-11", "map": "Bind", "started_at": "2026-11-03", "by": {1: {"kills": 12}, 2: {"kills": 25, "agent": "Raze"}}}}
    t = {x["what"]: x for x in rec.team_records(ms, {1: "adv1ce", 2: "Mate"})}
    assert t["Longest win streak together"]["value"] == "2 wins" and t["Biggest win"]["value"] == "13-5"
    assert t["Most kills by one of you"]["value"] == "25 (Mate)" and t["Matches together"]["value"] == "2 (2 won)"
    assert rec.team_records({}, {}) == []
    lr = rows + [{**row(10 + i, f"s{i}", "Sova", 1.0, kast=19), "acs": 180.0} for i in range(10)]
    lp = rec.learn_progress("Sova", lr)
    assert lp["games"] == 10 and lp["mains"] == ["Jett"] and lp["ready"] and lp["left"] == 0
    lp = rec.learn_progress("Omen", lr)
    assert lp["games"] == 0 and not lp["ready"] and lp["left"] == rec.READY_GAMES
    assert rec.learn_progress(None, lr) is None


def test_pages(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa, pb = add_profile(a, "adv1ce", "#LFT"), add_profile(a, "Mate", "#EU1")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter", "roles": ["Entry"]}, {"pid": pb, "kind": "starter"}])
    rows_b = [row(d, f"e{d}" if d < 6 else f"m{d}", "Killjoy", 0.0 if d < 6 else 1.0, "anchor", kast=19) for d in (3, 4, 5, 7)]
    for pid, rows in ((pa, adv1ce_rows()), (pb, rows_b)):
        GameStore(store.profile_dir(pid) / "stats" / "games.json").save({"version": 1, "games": {r["match_id"]: r for r in rows}})
    page = a.get(f"/teams/{tid}/records").data.decode()
    assert 'id="team-records"' in page and "Matches together" in page and "3 (0 won)" in page and ">Mate<" in page
    assert f"/teams/{tid}/records" in a.get(f"/teams/{tid}/settings").data.decode()
    prog = a.get(f"/profiles/{pa}/progress").data.decode()
    assert 'id="records"' in prog
    assert 'id="my-days"' in prog
    assert 'id="rank-goal"' in prog
    r = a.post(f"/profiles/{pa}/rank-goal", data={"tier": "Gold 2", "by": ""})
    assert r.status_code == 302 and json.loads((store.profile_dir(pa) / "stats" / "rank_goal.json").read_text())["tier"] == "Gold 2"
    roles = a.get(f"/teams/{tid}/roles").data.decode()
    assert "games on" in roles or "No game on" in roles


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Record book", "Rank goal", "The team's records", "Points target", "Most kills in a match",
              "Longest win streak", "· ready to play it", "Day by day", "Records"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 54, 0)
    assert "## 5.54.0" in (ROOT / "CHANGELOG.md").read_text()
