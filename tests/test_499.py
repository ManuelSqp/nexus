"""4.99: the role quiz (answers + games + the team's open roles), badges, the team's player cards and weekly letter."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import add_profile, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.stats import badges as bd  # noqa: E402
from nexus.stats import rolequiz as rq  # noqa: E402


def test_quiz_logic():
    entry = {q["id"]: 0 for q in rq.QUESTIONS}                       # the first answer is mostly the entry's
    lean = rq.lean(entry)
    assert max(lean, key=lean.get) == "Entry" and all(0 <= v <= 100 for v in lean.values())
    r = rq.result(entry, {}, ["Anchor"], {}, lambda role: ["Jett"])
    assert r["top"] == "Entry" and r["quiz_only"] and r["agents"] == ["Jett"] and r["answered"] == len(rq.QUESTIONS) and r["of"] == rq.TOTAL
    assert next(x for x in r["rows"] if x["role"] == "Anchor")["open"]
    games = {"Anchor": {"score": 100, "evidence": ["holds B"]}, "Entry": {"score": 0, "evidence": []}}
    r2 = rq.result(entry, games, [], {"def_site_focus": 0.7, "def_survive": 0.4}, None)
    assert not r2["quiz_only"] and next(x for x in r2["rows"] if x["role"] == "Entry")["score"] == round(0.5 * lean["Entry"])
    assert rq.clean_answers({"start": "1", "clutch": "9", "calls": "x"}) == {"start": 1}
    q = rq.coach_question(r)
    assert q.startswith("I did the role quiz. It says Entry") and "nobody in Anchor" in q and len(q) <= 600


def test_badges():
    b = {x["id"]: x for x in bd.badges({"streak": 35, "trainer": 50, "games": 1000})}
    assert b["streak"]["level"] == "silver" and b["streak"]["next"] == 100 and b["streak"]["to_next"] == 65
    assert b["trainer"]["level"] is None and b["trainer"]["pct"] == 50 and b["games"]["level"] == "gold" and b["games"]["next"] is None
    assert [x["id"] for x in bd.new_ones({"streak": "bronze"}, list(b.values())) if x["id"] in ("streak", "trainer")] == ["streak"]
    assert bd.walked({"w-aaaaaaaaaa": [{"reps": [5.0] * 8}], "w-bbbbbbbbbb": [{"reps": [5.0, None] * 4}], "g-x": [{"reps": [1.0] * 8}]}) == 1


def test_pages(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    store.update_user(store.user_by_name("manuel").id, display_name="adv1ce#LFT")       # 5.3.2: only the player himself
    page = c.get(f"/profiles/{pid}/role-quiz").data.decode()
    assert "Start the quiz" in page                                                    # 4.99.1: one at a time
    c.post(f"/profiles/{pid}/role-quiz", data={"act": "start"})
    for _ in range(rq.TOTAL):
        page = c.get(f"/profiles/{pid}/role-quiz").data.decode()
        import re
        qid = re.search(r'name="q" value="([^"]+)"', page).group(1)
        c.post(f"/profiles/{pid}/role-quiz", data={"act": "answer", "q": qid, "a": "0"})
    page = c.get(f"/profiles/{pid}/role-quiz").data.decode()
    assert 'id="result"' in page and "Ask the coach about it" in page and f"/profiles/{pid}/ask?q=I+did+the+role+quiz" in page
    page = c.get(f"/profiles/{pid}/ask?q=Hello+coach").data.decode()
    assert ">Hello coach</textarea>" in page
    page = c.get(f"/profiles/{pid}/badges").data.decode()
    assert "Every day" in page and "Aim trainer" in page and "Grinder" in page
    uid = store.user_by_name("manuel").id
    tid = store.create_team(uid, "Squad")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter", "roles": ["Entry"]}])
    page = c.get(f"/teams/{tid}/cards").data.decode()
    assert "Player cards" in page and "Role quiz" in page and "Entry" in page
    page = c.get(f"/teams/{tid}/letter").data.decode()
    assert "The week" in page and "Played" in page and "Practice" in page
    r = c.post(f"/teams/{tid}/letter", data={"action": "auto"})
    assert r.status_code == 302 and store.team(tid).sync_info["letter_auto"] is True
    tick = next(f for f in app.extensions["nexus"]["ticks"] if f.__name__ == "tick_letter")
    import datetime as dt
    assert tick(dt.datetime(2026, 12, 1, 11, 0)) == []                                          # Tuesday
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (4, 99, 0)
    assert json.dumps(rq.QUESTIONS)
