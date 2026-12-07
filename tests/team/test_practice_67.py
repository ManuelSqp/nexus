"""5.67: the daily 10 minutes (/today), coach playlists, the comms drill and the team's practice streaks."""
from datetime import date
from types import SimpleNamespace as NS

from helpers import add_profile, setup_admin

from nexus.discordbot import today_text
from nexus.stats import commsdrill as cdr
from nexus.stats import routine as rt


def test_routine():
    d = date(2026, 12, 7)
    steps = rt.routine(d, "Ascent", {"name": "A split"}, [{"step": "Go", "call": "smokes at 1:20"}])
    assert sum(s["mins"] for s in steps) == 10 and [s["kind"] for s in steps][0] == "aim"
    assert steps[2]["title"] == "Strat of the week: A split" and "smokes at 1:20" in steps[2]["detail"]
    kinds = {rt.routine(date(2026, 12, 7 + i), "Ascent", None)[1]["kind"] for i in range(3)}
    assert kinds == {"callouts", "lineup", "walk"}
    no = rt.routine(d, None, None)
    assert sum(s["mins"] for s in no) == 10 and no[1]["kind"] == "callouts"
    txt = today_text("Peek", steps, "https://n/x")
    assert txt.startswith("📅 **Peek") and "**3. Strat of the week: A split** (4 min)" in txt and "<https://n/x>" in txt


def _co(region, sup, x, y):
    c = NS(region=region, super_region=sup, x=x, y=y)
    c.label = f"{sup} {region}" if sup in ("A", "B", "C", "Mid") else region
    return c


CALLOUTS = [_co("Main", "B", 0, 0), _co("Heaven", "A", 100, 0), _co("Market", "Mid", 50, 50), _co("Spawn", "Attacker Side", 0, 100)]


def at(x, y):
    return min(CALLOUTS, key=lambda c: (c.x - x) ** 2 + (c.y - y) ** 2)


def test_spots_and_check():
    pl = lambda team, x, y: NS(puuid="p", team=team, x=x, y=y)        # noqa: E731
    kills = [NS(t_round_ms=20000, victim_team="US", victim_x=1, victim_y=1,
                player_locations=[pl("THEM", 1, 2), pl("US", 99, 1), pl("THEM", 0, 99)]),
             NS(t_round_ms=35000, victim_team="THEM", victim_x=99, victim_y=2, player_locations=[pl("THEM", 2, 2)])]
    found = cdr.spots(None, NS(kills=kills), "US", at)
    assert [s["label"] for s in found] == ["B Main", "A Heaven"] and found[0]["n"] == 2 and found[1]["t"] == 35.0
    r = cdr.check("two bee main, one market", found, CALLOUTS)
    assert [s["label"] for s in r["called"]] == ["B Main"] and [s["label"] for s in r["missed"]] == ["A Heaven"]
    assert r["score"] == 50 and r["extra"] == ["Mid Market"]
    assert cdr.check("heaven", found, CALLOUTS)["score"] == 0       # "heaven" is generic: needs the site
    assert cdr.check("a heaven", found, CALLOUTS)["score"] == 50
    assert cdr.check("", [], CALLOUTS)["score"] == 0


def test_playlists_and_streaks(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa, pb = add_profile(a, "adv1ce", "#LFT"), add_profile(a, "Mate", "#EU1")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter"}, {"pid": pb, "kind": "starter"}], maps=["Ascent"])
    page = a.get(f"/teams/{tid}/practice").data.decode()
    assert 'id="streaks"' in page and "Practice streaks" in page and 'id="playlists"' in page
    url = f"/teams/{tid}/playlists"
    a.post(url, data={"name": "", "mine5": "1"})
    assert not store.team(tid).sync_info.get("playlists")
    assert a.post(url, data={"name": "x", "for": "999", "mine5": "1"}).status_code == 400
    a.post(url, data={"name": "Before scrims", "for": "0", "mine5": "1", "map": "Ascent", "walk": "1"})
    a.post(url, data={"name": "Only Mate", "for": str(pb), "map": "Ascent", "lineup": "1"})
    a.post(url, data={"name": "Bad map", "for": "0", "map": "../x", "walk": "1"})
    pls = store.team(tid).sync_info["playlists"]
    assert [(p["name"], p["items"]) for p in pls] == [("Before scrims", ["mine5", "walk@Ascent"]), ("Only Mate", ["lineup@Ascent"])]
    today = a.get(f"/profiles/{pa}/today").data.decode()
    sec = today.split('id="playlists"', 1)[1].split("</section>", 1)[0]
    assert "Before scrims" in sec and "Only Mate" not in sec and ">Start<" in sec and "1 drill" in sec
    assert "Only Mate" in a.get(f"/profiles/{pb}/today").data.decode()
    a.post(url, data={"act": "remove", "id": pls[0]["id"]})
    assert [p["name"] for p in store.team(tid).sync_info["playlists"]] == ["Only Mate"]


def test_drill_page(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    tid = store.create_team(me.id, "Peek")
    page = a.get(f"/teams/{tid}/comms/drill").data.decode()
    assert "Comms drill" in page and "No matches yet" in page
    assert f"/teams/{tid}/comms/drill" in a.get(f"/teams/{tid}/comms").data.decode()
    assert a.get(f"/teams/{tid}/comms/drill?match=../../etc").status_code == 200
