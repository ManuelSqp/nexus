"""5.74: check-in habits in the habit tracker, clip of the week, what the opponent did differently."""
import json
import time
from collections import Counter
from datetime import date
from types import SimpleNamespace as NS

from helpers import add_profile, setup_admin

from nexus.stats import checkins as ck
from nexus.stats import clipvote as cv
from nexus.stats import evening as ev
from nexus.stats import oppdiff as od


def test_key_rounds_weights():
    rs = [{"n": 1, "tags": ["retake_lost"], "buy": None, "won": False}, {"n": 2, "tags": ["untraded"], "buy": None, "won": False},
          {"n": 3, "tags": [], "buy": None, "won": True}]
    assert ev.key_rounds(rs, 1) == [1] and ev.key_rounds(rs) == [1, 2]


def test_clipvote():
    assert cv.week_key(date(2026, 12, 7)) == "2026-W50"
    clips = [{"id": "a", "at": 1}, {"id": "b", "at": 2}]
    assert cv.winner({"1": "b", "2": "a"}, clips)["id"] == "a"          # tie: the earlier
    assert cv.winner({"1": "b", "2": "b", "3": "a"}, clips) == {"id": "b", "at": 2, "votes": 2}
    assert cv.winner({}, clips) is None and cv.winner({"1": "zz"}, clips) is None


def test_oppdiff():
    def pl(site, s):
        return NS(site=site, team="Blue", t_round_ms=s * 1000)
    def rnd(p):                                                        # noqa: E306
        return NS(plant=p, side_of=lambda t: "attack")
    m = NS(map_name="Bind", rounds=[rnd(pl("B", 30)), rnd(pl("B", 35)), rnd(pl("A", 40)), rnd(None)],
           players_on=lambda t: [NS(agent=a) for a in ("Raze", "Skye", "Viper", "Brimstone", "Cypher")])
    vs = od.against_us([(m, "Blue")])
    assert vs["Bind"]["sites"] == {"B": 2, "A": 1} and vs["Bind"]["plant_s"] == 35
    s = {"maps": {"Bind": {"comps": [{"agents": ["Jett", "Skye", "Viper", "Brimstone", "Cypher"]}],
                           "attack": {"sites_hit": {"A": {"plants": 5}, "B": {"plants": 1}}, "plant_median_s": 60}}}}
    ls = od.lines(s, vs)
    assert len(ls) == 3 and "they planted B most against you" in ls[1] and "faster" in ls[2]


def test_checkin_habits_tracked(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter"}])
    from test_roles_day_by_day import row
    sr = app.extensions["nexus"]["stats"]
    rows = [row(d, f"m{d}") for d in range(1, 9)]
    p = sr.games(pa).path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"version": 1, "games": {r["match_id"]: r for r in rows}}))
    ck.record(sr.team_dir(tid), "m1", pa, None, 3, 3, "", None, "nobody traded, died alone")
    page = a.get(f"/profiles/{pa}/habits").data.decode()
    assert "Check-in (Peek)" in page


def test_clips_page(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter"}])
    sr = app.extensions["nexus"]["stats"]
    from nexus.stats.games import GameStore
    mid = "11111111-2222-3333-4444-555555555555"
    p = sr.games(pa).path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"version": 1, "games": {mid: {"match_id": mid, "map": "Bind", "started_at": "2026-12-01T19:00:00+00:00"}}}))
    GameStore(p).load()
    d = store.data_dir / "clips3d" / mid
    d.mkdir(parents=True)
    (d / "c1.webm").write_bytes(b"\x1a\x45\xdf\xa3x")
    (d / "index.json").write_text(json.dumps([{"id": "c1", "ext": "webm", "round": 4, "t": 1, "note": "ace", "uid": me.id,
                                               "by": "manuel", "at": int(time.time()), "mb": 0.1}]))
    page = a.get(f"/teams/{tid}/clips").data.decode()
    assert "R5" in page and "ace" in page
    assert a.post(f"/teams/{tid}/clips", data={"clip": "nope"}).status_code == 400
    a.post(f"/teams/{tid}/clips", data={"clip": "c1"})
    assert "✓ your vote" in a.get(f"/teams/{tid}/clips").data.decode()
    votes = store.team(tid).sync_info["clip_votes"]
    assert Counter(list(votes.values())[0].values()) == {"c1": 1}
