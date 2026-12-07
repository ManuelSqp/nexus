"""5.73: the timeout card, round notes, who warmed up, the last match's three numbers, the veto check."""
from types import SimpleNamespace as NS

from helpers import add_profile, setup_admin

from nexus.stats import matchday as mdy
from nexus.stats import postmatch as pm


def test_timeout():
    W, L = {"won": True}, {"won": False}
    assert mdy.timeout([], "attack") is None
    t = mdy.timeout([W, L, L, L], "attack")
    assert t["last"] == ["L", "L", "L"] and t["run"] == 3 and t["say"].startswith("Breathe") and "Attack" in t["say"]
    assert mdy.timeout([L, W], "defense")["say"].startswith("Keep doing")


def _k(t, victim, vteam, killer, kteam):
    return NS(t_round_ms=t, victim=victim, victim_team=vteam, killer=killer, killer_team=kteam)


def test_postmatch():
    def rnd(kills, plant=None, won=True):
        return NS(kills=kills, plant=plant, winning_team="Red" if won else "Blue", side_of=lambda t: "attack")
    m1 = NS(match_id="a", map_name="Bind", started_at="1", rounds=[
        rnd([_k(1000, "x", "Red", "e", "Blue"), _k(2000, "e", "Blue", "y", "Red")], NS(team="Red"), True),
        rnd([_k(1000, "e2", "Blue", "x", "Red")], None, True)])
    m2 = NS(match_id="b", map_name="Ascent", started_at="2", rounds=[
        rnd([_k(1000, "x", "Red", "e", "Blue")], NS(team="Red"), False),
        rnd([_k(1000, "y", "Red", "e", "Blue")], None, False)])
    n = pm.numbers(m1, "Red")
    assert n == {"first_death": 50, "traded": 100, "postplant": 100, "rounds": 2}
    c = pm.compare([(m2, "Red"), (m1, "Red")][::-1])            # sorted by start: m2 is the last
    assert c["map"] == "Ascent" and c["last"]["first_death"] == 100 and c["avg"]["first_death"] == 50
    assert any("died first" in x for x in c["lines"]) and any("trades" in x for x in c["lines"])
    assert pm.compare([]) is None


def test_matchday_api(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter", "user_id": me.id}], maps=["Bind"])
    page = a.get(f"/teams/{tid}/match?map=Bind").data.decode()
    assert 'id="md-timeout"' in page and 'id="md-notes"' in page and 'id="md-warm"' in page
    api = f"/api/teams/{tid}/matchday"
    assert a.post(api, json={"act": "note", "text": "  "}).status_code == 400
    a.post(f"/api/teams/{tid}/buy", json={"act": "lost"})
    d = a.post(api, json={"act": "note", "text": "their Jett dashes A main"}).get_json()
    assert d["notes"][-1]["round"] == 2 and d["timeout"]["last"] == ["L"] and d["warm"] == [{"name": "adv1ce", "done": False}]
    notes = app.extensions["nexus"]["round_notes"](tid)
    assert list(notes.values())[0][0]["text"] == "their Jett dashes A main"
    assert "their Jett dashes A main" in a.get(f"/teams/{tid}/review-evening").data.decode()
