"""5.68: welcome tour, goal pool, notes per opponent, team badges, the captain's weekly email."""
import datetime as dt

from helpers import add_profile, setup_admin

from nexus.stats import goalpool as gp
from nexus.stats import oppnotes as on
from nexus.stats import teambadges as tb
from nexus.stats import teamwelcome as tw
from nexus.stats import weekmail as wm


def test_badges():
    b = {x["id"]: x for x in tb.badges({"games": 60, "wins": 4, "streak": 8})}
    assert b["games"]["level_name"] == "silver" and b["games"]["next"] == 200
    assert b["wins"]["level"] == 0 and b["wins"]["pct"] == 80
    assert b["streak"]["level_name"] == "gold" and b["streak"]["next"] is None and b["strats"]["count"] == 0
    rows = {1: [{"match_id": "a", "started_at": "1", "won": 1}, {"match_id": "b", "started_at": "2", "won": 1},
                {"match_id": "c", "started_at": "3", "won": 0}],
            2: [{"match_id": "a", "won": 1}, {"match_id": "b", "won": 1}, {"match_id": "c", "won": 0}, {"match_id": "x"}]}
    g = tb.together(rows, 2)
    assert [x["match_id"] for x in g] == ["a", "b", "c"] and tb.best_run(g) == 2
    assert tb.all_practised({1: {"d1": 1, "d2": 1}, 2: {"d2": 1}, 3: {}}) == 1 and tb.all_practised({1: {"d": 1}}) == 0


def test_goal_pool():
    items = [{"uid": 1, "text": "Better aim!", "kind": "personal"}, {"uid": 2, "text": "better  aim", "kind": "personal", "done": True},
             {"uid": 2, "text": "Reach Diamond", "kind": "team"}, {"uid": 1, "text": "  ", "kind": "team"},
             {"uid": 1, "text": "Get better aim", "kind": "personal"}]
    p = gp.pool(items)
    assert p["personal"] == [{"text": "Better aim!", "n": 2, "done": 1}]
    assert p["team"] == [{"text": "Reach Diamond", "n": 1, "done": 0}]
    assert "uid" not in str(p) and len(gp.mine(items, 2)) == 2


def test_opp_notes():
    notes = []
    assert on.add(notes, "n1", 1, "A", "they rush B", 1.0) and not on.add(notes, "n2", 1, "A", "  ", 1.0)
    assert on.add(notes, "r1", 2, "B", "only on pistols", 2.0, "n1") and not on.add(notes, "r2", 2, "B", "x", 2.0, "nope")
    assert notes[0]["replies"][0]["text"] == "only on pistols"
    assert not on.remove(notes, "n1", 2, False) and on.remove(notes, "r1", 2, False) and on.remove(notes, "n1", 9, True)
    assert notes == []


def test_welcome_steps():
    ss = tw.steps(["Ascent"], [{"id": 5, "name": "A split", "map": "Ascent", "side": "attack"}])
    assert [s["id"] for s in ss if s["part"] == "learn"] == ["callouts-Ascent", "strat-5", "strat-quiz"]
    assert not tw.open_step(ss, set(), "strat-5") and tw.open_step(ss, set(), "tour-home")
    tour = {s["id"] for s in ss if s["part"] == "tour"}
    assert tw.tour_done(ss, tour) and tw.open_step(ss, tour, "strat-5")
    assert tw.progress(ss, tour)["done"] == len(tour)


def test_team_text():
    now = dt.datetime(2026, 12, 7, 9, 0, tzinfo=dt.timezone.utc)
    r = lambda mid, won: {"match_id": mid, "started_at": "2026-12-05T19:00:00+00:00", "won": won}   # noqa: E731
    team = {"name": "Peek", "tid": 3, "goals": 4, "members": [
        {"name": "A", "rows": [r("m1", 1), r("m2", 0)], "days": {"2026-12-05": ["drills"], "2026-12-06": ["trainer"]}},
        {"name": "B", "rows": [r("m1", 1)], "days": {}}]}
    txt = wm.team_text(team, now, "https://n")
    assert "Team Peek" in txt and "Together: 1 games, 1 won" in txt and "A 2 days" in txt and "Didn't practise: B" in txt
    assert "Goals in the pool: 4" in txt and "https://n/teams/3/practice" in txt
    assert wm.team_text({"name": "x", "members": [{"name": "A", "rows": [], "days": {}}]}, now) is None
    s, body = wm.week_text("u", [], now, teams=[txt])
    assert "Team Peek" in body


def test_pages(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter"}], maps=["Ascent"])
    store.create_strat(tid, me.id, "Ascent", "attack", "A split", {"steps": []})
    # welcome
    page = a.get(f"/teams/{tid}/welcome").data.decode()
    assert "1. The tour: where is what" in page and "Opens once the tour is done." in page
    a.post(f"/teams/{tid}/welcome", data={"step": "callouts-Ascent"})
    sr = app.extensions["nexus"]["stats"]
    wf = sr.team_dir(tid) / "welcome.json"
    assert not wf.exists() or "callouts-Ascent" not in wf.read_text()          # locked until the tour is done
    for s in tw.TOUR:
        a.post(f"/teams/{tid}/welcome", data={"step": s[0]})
    a.post(f"/teams/{tid}/welcome", data={"step": "callouts-Ascent"})
    page = a.get(f"/teams/{tid}/welcome").data.decode()
    assert "Opens once the tour is done." not in page and f"{len(tw.TOUR) + 1}/" in page
    assert a.post(f"/teams/{tid}/welcome", data={"step": "nope"}).status_code == 400
    # goals
    a.post(f"/teams/{tid}/goals", data={"text": "Better aim", "kind": "personal"})
    a.post(f"/teams/{tid}/goals", data={"text": "Reach Diamond", "kind": "team"})
    page = a.get(f"/teams/{tid}/goals").data.decode()
    pool = page.split('id="mine"')[0]
    assert "Better aim" in pool and "Reach Diamond" in pool and "manuel" not in pool.split("The pool")[1]
    assert a.post(f"/teams/{tid}/goals", data={"act": "remove", "id": "zz"}).status_code == 404
    # notes on an opponent (route works without a scouted page)
    r = a.post(f"/teams/{tid}/premier/team/abc-1/notes", data={"text": "they rush B"})
    assert r.status_code == 302 and "#opp-notes" in r.headers["Location"]
    assert app.extensions["nexus"]["opp_notes"](tid, "abc-1")[0]["text"] == "they rush B"
    assert a.post(f"/teams/{tid}/premier/team/a%2Fb/notes", data={"text": "x"}).status_code == 404
    # badges
    page = a.get(f"/teams/{tid}/records").data.decode()
    assert 'id="team-badges"' in page and "Playbook" in page and "1 strats in the strat book" in page
