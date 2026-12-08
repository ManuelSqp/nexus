"""5.79: practice ticks itself: trainer runs, KovaaK's scores and deathmatch games count; the Range still needs a tap."""
import json
from datetime import date

from helpers import add_profile, setup_admin

from nexus.stats import monthly as mo


def test_practice_days_more():
    d = mo.practice_days([], {}, [], [], [], [{"d": "2026-12-08"}], ["2026-12-07"])
    assert d == {"2026-12-08": {"kovaaks"}, "2026-12-07": {"deathmatch"}}


def test_training_ticks_itself(app):
    a = setup_admin(app)
    pa = add_profile(a, "adv1ce", "#LFT")
    sr = app.extensions["nexus"]["stats"]
    today = date.today().isoformat()
    p = sr.games(pa).path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"version": 1, "games": {"m1": {"match_id": "m1", "queue": "deathmatch", "started_at": f"{today}T18:00:00+00:00"}}}))
    page = a.get(f"/profiles/{pa}/training").data.decode()
    assert "Did it in the Range" not in page
    assert app.extensions["nexus"]["aim_auto_done"](pa, "b-hsdm", today)
    assert not app.extensions["nexus"]["aim_auto_done"](pa, "b-range", today)
    assert app.extensions["nexus"]["practice_streak"](pa)["today"]


def test_star_lastmap_overtime():
    from types import SimpleNamespace as NS

    from nexus.stats import matchday as mdy
    s = {"players": [{"name": "A", "games": 5, "acs": 210, "kd": 1.1, "agents": [{"agent": "Jett"}], "first_duel_share": 0.35, "first_duels_won": 0.6},
                     {"name": "B", "games": 1, "acs": 400, "agents": [{"agent": "Raze"}]}]}
    st = mdy.star(s)
    assert st["name"] == "A" and st["agent"] == "Jett" and "35% of their first duels" in st["line"] and mdy.star({}) is None
    W, L = {"won": True}, {"won": False}
    assert mdy.overtime([W] * 12 + [L] * 12) and not mdy.overtime([W] * 13 + [L] * 11)
    m = NS(map_name="Bind", started_at="2026-12-01", rounds=[NS(kills=[], plant=None, winning_team="Red", side_of=lambda t: "attack")])
    assert mdy.last_on_map([(m, "Red")], "Bind")[0]["score"] == "1–0" and mdy.last_on_map([(m, "Red")], "Haven") == []


def test_ot_plan_page(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, maps=["Bind"])
    a.post(f"/teams/{tid}/match/overtime", data={"map": "Bind", "plan": "A split both sides"})
    page = a.get(f"/teams/{tid}/match?map=Bind").data.decode()
    assert 'id="md-ot"' in page and "A split both sides" in page
    assert a.post(f"/teams/{tid}/match/overtime", data={"map": "Nope", "plan": "x"}).status_code == 400
