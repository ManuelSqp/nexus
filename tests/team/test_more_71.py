"""5.71: deaths this month against last, the spike, the scrim finder, the counter-strafe drill, the lineup quiz and
the sleep log."""
import random
import re
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace as NS

from helpers import add_profile, setup_admin

from nexus.stats import heatmonth as hm
from nexus.stats import lineupquiz as lq
from nexus.stats import scrimboard as sb
from nexus.stats import sessions as ses
from nexus.stats import strafe as sf
from nexus.stats import teamrounds as trd


def test_heatmonth():
    now = datetime(2026, 12, 7, tzinfo=timezone.utc)
    r = lambda days, deaths: {"map": "Ascent", "source": "full", "started_at": (now - timedelta(days=days)).isoformat(),   # noqa: E731
                              "deaths_at": deaths}
    rows = [r(i, [["attack", "A Main"]]) for i in range(1, 4)] + [r(35 + i, [["attack", "B Main"], ["attack", "B Main"]]) for i in range(3)]
    c = hm.compare(rows, "Ascent", now)
    assert c["this_games"] == 3 and c["last_games"] == 3
    assert c["more"][0]["label"] == "A Main" and c["more"][0]["now"] == 1.0
    assert c["less"][0]["label"] == "B Main" and c["less"][0]["before"] == 2.0
    assert hm.compare(rows[:2] + rows[3:], "Ascent", now) is None


def test_spike():
    p = lambda pu, team: NS(puuid=pu, team=team)                    # noqa: E731
    us = [p("a", "Red"), p("b", "Red")]

    class M:
        map_name = "Bind"

        def __init__(self, rounds):
            self.rounds = rounds

        def players_on(self, team):
            return us if team == "Red" else []
    def rnd(att, won, plant=None, kills=()):                          # noqa: E306
        return NS(side_of=lambda t, a=att: "attack" if a else "defense", winning_team="Red" if won else "Blue",
                  plant=plant, kills=list(kills))
    pl = lambda who, s: NS(player=who, team="Red", site="A", t_round_ms=s * 1000)   # noqa: E731
    k = lambda v: NS(victim=v)                                         # noqa: E731
    m = M([rnd(True, True, pl("a", 40)), rnd(True, False, pl("a", 60)), rnd(True, False, None, [k("a"), k("b")]),
           rnd(True, False, None, [k("a")]), rnd(False, True)])
    s = trd.spike([(m, "Red")], {"a": "Alpha"})
    assert s["rounds"] == 4 and s["planted"] == 2 and s["win_planted"] == 50 and s["median_s"] == 60
    assert s["planters"] == [{"name": "Alpha", "plants": 2, "won": 50, "share": 100}]
    assert s["no_plant"] == {"dead": 1, "time": 1} and s["sites"] == {"Bind": {"A": 2}}


def test_scrimboard_pure():
    today = date(2026, 12, 7)
    assert sb.clean({"date": "2026-12-01", "time": "19:00"}, [], today) is None
    assert sb.clean({"date": "2026-12-09", "time": "7pm"}, [], today) is None
    p = sb.clean({"date": "2026-12-09", "time": "19:30", "maps": ["Bind", "Nope"], "note": "bo1"}, ["Bind"], today)
    assert p == {"date": "2026-12-09", "time": "19:30", "maps": ["Bind"], "note": "bo1"}
    post = {**p, "tid": 1, "team": "A", "asks": []}
    assert not sb.ask(post, 1, "A", 1, "") and sb.ask(post, 2, "B", 5, "hi") and not sb.ask(post, 2, "B", 5, "")
    assert sb.accept(post, 3) is None and sb.accept(post, 2)["team"] == "B" and post["with"]["tid"] == 2
    assert sb.open_posts([post], today) == []


def test_scrim_board_pages(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    t1, t2 = store.create_team(me.id, "Peek"), store.create_team(me.id, "Other")
    day = (date.today() + timedelta(days=2)).isoformat()
    a.post("/scrims", data={"act": "post", "tid": str(t1), "date": day, "time": "19:30", "maps": ["Bind"], "note": "bo1"})
    page = a.get("/scrims").data.decode()
    assert "Peek" in page and "bo1" in page
    import json
    posts = json.loads((store.data_dir / "scrimboard.json").read_text())["posts"]
    pid_ = posts[0]["id"]
    a.post("/scrims", data={"act": "ask", "id": pid_, "tid": str(t2), "msg": "gl"})
    a.post("/scrims", data={"act": "accept", "id": pid_, "tid": str(t2)})
    ev1 = store.team(t1).sync_info["events"][0]
    ev2 = store.team(t2).sync_info["events"][0]
    assert ev1["title"] == "vs Other" and ev2["title"] == "vs Peek" and ev1["date"] == day and ev1["kind"] == "scrim"
    assert "Booked" in a.get("/scrims").data.decode()
    assert a.post("/scrims", data={"act": "post", "tid": "999", "date": day, "time": "19:30"}).status_code == 403
    assert "Find a scrim on this server" in a.get(f"/teams/{t1}/scrims").data.decode()


def test_strafe():
    assert sf.judge({"v": 0.5, "ms": 50}) == "early" and sf.judge({"v": 0.1, "ms": 400}) == "slow"
    assert sf.judge({"v": 0.0, "ms": 80, "counter": True}) == "good"
    s = sf.summary([{"v": 0, "ms": 100, "counter": True}, {"v": 0.6, "ms": -1}, {"v": 0.2, "ms": 300}, {"v": 0, "ms": 60}])
    assert s == {"n": 4, "good": 50, "early": 25, "slow": 25, "ms": 80, "counter": 25}
    assert sf.clean([{"ms": "9999", "v": 5}, {"x": 1}]) == [{"ms": 5000, "v": 1.0, "counter": False}]


def test_strafe_page(app):
    a = setup_admin(app)
    pa = add_profile(a, "adv1ce", "#LFT")
    assert "Counter-strafe" in a.get(f"/profiles/{pa}/strafe").data.decode()
    assert a.post(f"/profiles/{pa}/strafe", json={"shots": [{"ms": 1, "v": 0}]}).status_code == 400
    d = a.post(f"/profiles/{pa}/strafe", json={"shots": [{"ms": 80, "v": 0, "counter": True}] * 6}).get_json()
    assert d["good"] == 100
    assert "100%</b> on time" in a.get(f"/profiles/{pa}/strafe").data.decode()
    assert f"/profiles/{pa}/strafe" in a.get(f"/profiles/{pa}/trainer").data.decode()


def test_lineup_quiz():
    ls = [{"id": i, "map": "Bind", "agent": "Sova" if i < 3 else "Viper", "title": f"L{i}", "thumb": "x" if i != 4 else None}
          for i in range(1, 6)]
    q = lq.question(ls, random.Random(1))
    assert q and q["id"] in {1, 2, 3, 5} and len(q["options"]) == 4 and q["id"] in [o["id"] for o in q["options"]]
    assert lq.question(ls[:1]) is None and lq.question(ls, map_name="Haven") is None


def test_lineup_quiz_page(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    tid = store.create_team(me.id, "Peek")
    assert "needs 2 or more lineups" in a.get(f"/teams/{tid}/lineups/quiz").data.decode()
    for i, vid in enumerate(("abcdefghijk", "bcdefghijkl")):
        store.add_lineup(tid, me.id, map="Bind", agent="Sova", ability="Recon", side="attack", site="A", title=f"Dart {i}", url=f"https://youtu.be/{vid}", notes="")
    page = a.get(f"/teams/{tid}/lineups/quiz").data.decode()
    assert re.search(r'<img src="https://i\.ytimg\.com/vi/[a-z]{11}/', page) and "Which lineup is this?" in page
    lid = store.lineups(tid)[0]["id"]
    assert "Right!" in a.post(f"/teams/{tid}/lineups/quiz", data={"q": lid, "pick": lid}).data.decode()


def test_sleep(app):
    rows = []
    for i in range(12):
        d = datetime(2026, 11, 1 + i, 20, 0).astimezone()
        rows.append({"started_at": d.isoformat(), "won": i % 2 == 0, "acs": 200})
    sleep = {(datetime(2026, 11, 1 + i).date()).isoformat(): (5 if i < 6 else 8) for i in range(12)}
    b = {x["key"]: x for x in ses.by_sleep(rows, sleep)}
    assert b["short"]["games"] == 6 and b["long"]["games"] == 6 and "mid" not in b
    assert ses.by_sleep(rows[:5], sleep) is None
    a = setup_admin(app)
    pa = add_profile(a, "adv1ce", "#LFT")
    assert "Log my sleep" in a.get(f"/profiles/{pa}/today").data.decode()
    a.post(f"/profiles/{pa}/today/sleep", data={"act": "on"})
    a.post(f"/profiles/{pa}/today/sleep", data={"act": "log", "hours": "7,5"})
    assert 'value="7.5"' in a.get(f"/profiles/{pa}/today").data.decode()
    assert a.post(f"/profiles/{pa}/today/sleep", data={"act": "log", "hours": "30"}).status_code == 400
    a.post(f"/profiles/{pa}/today/sleep", data={"act": "off"})
    assert "Log my sleep" in a.get(f"/profiles/{pa}/today").data.decode()
