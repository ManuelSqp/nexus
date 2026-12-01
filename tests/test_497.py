"""4.97: the Premier points over the stage (Riot's rule over the reviewed matches, the real numbers on the way, the
playoff line) and the season review (record, maps, strats, what kept coming back), also to Discord."""
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import add_profile, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.stats import premier_schedule as ps  # noqa: E402
from nexus.stats import season as se  # noqa: E402

ROOT = Path(__file__).parent.parent
SCHED = {"id": "T1", "weeks": [{"week": 1, "map": "Bind", "starts": "2026-10-07", "ends": "2026-10-13"},
                               {"week": 2, "map": "Lotus", "starts": "2026-10-14", "ends": "2026-10-20"}]}


def rv(day, won, m="Bind", **kw):
    return {"started_at": f"{day}T20:00:00Z", "won": won, "map": m, "score": "13–9" if won else "9–13", "opponent": "X#1", **kw}


def test_points_and_review():
    rs = [rv("2026-10-08", True), rv("2026-10-10", False), rv("2026-10-11", True),          # 3rd of week 1: not counted
          rv("2026-10-15", True, "Lotus"), rv("2026-10-12", True, tournament=True), rv("2026-11-01", True)]   # outside
    p = se.points(rs, SCHED, [["2026-10-20", 200]])
    assert [m["delta"] for m in p["matches"]] == [100, 25, 0, 100] and p["total"] == 225
    assert [m["counted"] for m in p["matches"]] == [True, True, False, True] and p["need"] == 600
    c = se.chart(p)
    assert len(c["pts"]) == 5 and c["pts"][0]["start"] and c["need_y"] < c["base"]
    assert se.snapshot([["2026-10-20", 200]], 225, "2026-10-20") == [["2026-10-20", 225]]
    assert se.snapshot([], None, "2026-10-20") == [] and len(se.snapshot([[f"d{i}", i] for i in range(200)], 1, "z")) == se.KEEP_SNAPSHOTS
    r = se.review(rs, SCHED, {"points": 225, "place": 4, "division": 13}, [{"id": 1, "name": "A split", "map": "Bind", "side": "attack"}],
                  {1: {"ran": 6, "won": 4, "pct": 67}}, [{"text": "opening duels lost", "in": 3, "of": 4}])
    assert (r["won"], r["lost"], r["games"]) == (3, 1, 4) and r["points"] == 225 and r["estimated"] == 225
    assert r["maps"][0] == {"map": "Lotus", "won": 1, "lost": 0, "pct": 100} and r["best_map"]["map"] == "Lotus"
    assert r["strats_best"][0]["name"] == "A split" and r["matches"][0]["map"] == "Lotus"
    t = se.discord_text("Peek911", r, "T1")
    assert "3–1 in 4 matches · 225 points · place 4 in division 13" in t and "Bind 2–1" in t and "A split (67 % of 6)" in t


def test_pages(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    uid = store.user_by_name("manuel").id
    tid = store.create_team(uid, "Squad")
    today = datetime.date.today()
    d = lambda k: (today + datetime.timedelta(days=k)).isoformat()              # noqa: E731
    monkeypatch.setattr(ps, "BUILTIN", {"id": "T", "source": "t", "playoffs": None,
                                        "weeks": [{"week": 1, "map": "Lotus", "starts": d(-10), "ends": d(30)}]})
    store.update_team(tid, premier={"tag": "SQD", "name": "Squad", "region": "eu", "placement": {"points": 125, "place": 3, "division": 13}})
    pj = app.extensions["nexus"]["premier"]
    rdir = pj.sr.team_dir(tid) / "reviews"
    rdir.mkdir(parents=True, exist_ok=True)
    import json
    (rdir / "m1.json").write_text(json.dumps({**rv(d(-2), True, "Lotus"), "match_id": "m1"}))
    (rdir / "m2.json").write_text(json.dumps({**rv(d(-1), False, "Lotus"), "match_id": "m2"}))
    page = c.get(f"/teams/{tid}/premier").data.decode()
    assert 'id="points"' in page and "Points this stage" in page and "Riot says 125" in page and "class=\"ptsvg\"" in page
    assert store.team(tid).sync_info["points_hist"] == [[today.isoformat(), 125]]
    page = c.get(f"/teams/{tid}/premier/season-review").data.decode()
    assert "Season review" in page and "1–1" in page and "Every match" in page and "place in division 13" in page
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (4, 97, 0)
