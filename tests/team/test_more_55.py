"""5.55: the reaction test, high contrast, the round's win chance in review evenings, head-to-head against Premier
opponents, stand-ins by team role, mood and comms against results, drills for your role and tonight's agenda."""
import json
from pathlib import Path

from helpers import add_profile, setup_admin
from test_roles_day_by_day import adv1ce_rows, row

from nexus.stats import checkins as ck
from nexus.stats import winchance as wc
from nexus.stats.games import GameStore
from nexus.web import availability as av
from nexus.web import reaction as rx

ROOT = Path(__file__).parents[2]


def test_reaction(app):
    assert rx.clean([250, 99, 2000, 300, 280, "x"]) == [250, 300, 280] and rx.clean([250, 260]) is None
    s = rx.summary([{"median": m} for m in [300] * 10 + [250] * 10])
    assert s == {"sessions": 20, "best": 250, "last": 250, "avg10": 250, "before": 300}
    assert rx.summary([]) == {"sessions": 0}
    c = setup_admin(app)
    pid = add_profile(c)
    page = c.get(f"/profiles/{pid}/reaction").data.decode()
    assert 'id="rx"' in page and "five tries" in page.lower()
    assert c.post(f"/api/profiles/{pid}/reaction", json={"ms": [1]}).status_code == 400
    r = c.post(f"/api/profiles/{pid}/reaction", json={"ms": [250, 230, 270, 240, 260]})
    assert r.get_json()["run"]["median"] == 250 and r.get_json()["summary"]["best"] == 250
    assert "250 ms" in c.get(f"/profiles/{pid}/reaction").data.decode()
    assert any(x["label"].endswith("reaction time") for x in c.get("/api/search-index").get_json())


def test_high_contrast(app):
    c = setup_admin(app)
    c.post("/account", data={"look": "1", "style": "classic", "contrast": "high"})
    assert 'class="skin-classic hc' in c.get("/account").data.decode()
    c.post("/account", data={"look": "1", "style": "classic", "contrast": "auto"})
    assert " hc-auto" in c.get("/account").data.decode()
    c.post("/account", data={"look": "1", "style": "classic", "contrast": ""})
    assert " hc" not in c.get("/account").data.decode().split("<body", 1)[1].split(">", 1)[0]
    css = (ROOT / "nexus/web/static/app.css").read_text()
    assert "body.hc{" in css and "@media (prefers-contrast: more)" in css


def test_win_chance():
    assert 0.4 < wc.attack_chance(5, 5, False) < 0.5 and wc.attack_chance(5, 5, True) > 0.65
    assert wc.attack_chance(0, 3, False) == 0 and wc.attack_chance(2, 0, False) == 1 and wc.attack_chance(0, 2, True) == wc.NOBODY_PLANTED
    assert wc.attack_chance(4, 5, False) < wc.attack_chance(5, 5, False) < wc.attack_chance(5, 4, False)
    sw = wc.swings([{"ms": 10000, "ours": True}, {"ms": 20000, "ours": False}, {"ms": 50000, "ours": False}], "defense", 40.0)
    assert sw[0]["after"] > sw[0]["before"] and sw[1]["change"] < 0 and sw[2]["before"] < sw[1]["after"]   # the plant
    js = (ROOT / "nexus/web/static/evening.js").read_text()
    assert "const x = 0.62 * (att - dfn) + (planted ? 0.9 : -0.1);" in js and "if (att <= 0) return planted ? 0.55 : 0;" in js
    assert wc.PER_PLAYER == 0.62 and wc.PLANTED == 0.9 and wc.BASE == -0.1 and wc.NOBODY_PLANTED == 0.55


def test_standin_by_role():
    rows_by = {1: [row(d, f"a{d}", "Jett", style="entry") for d in range(2, 9)],
               2: [row(d, f"b{d}", "Raze", style="entry") for d in range(2, 9)],
               3: [row(d, f"c{d}", "Cypher", style="lurk") for d in range(2, 9)]}
    members = [{"pid": 1, "name": "A", "kind": "starter", "roles": ["Entry"]}, {"pid": 2, "name": "B", "kind": "sub"},
               {"pid": 3, "name": "C", "kind": "sub"}]
    marks = {(1, "2026-12-06"): {"state": "no"}, (2, "2026-12-06"): {"state": "yes"}, (3, "2026-12-06"): {"state": "yes"}}
    s = av.day_summary({"day": "2026-12-06"}, members, marks, [{"pid": 1, "agent": "Neon"}], rows_by)
    slot = s["missing"][0]
    assert slot["team_role"] == "Entry" and [c["name"] for c in slot["subs"]] == ["B", "C"]
    assert slot["subs"][0]["role_fit"] > slot["subs"][1]["role_fit"]


def test_mood_results():
    data = {"m1": {"1": {"comms": 5, "mood": 5}, "2": {"comms": 4, "mood": 2}},
            "m2": {"1": {"comms": 2, "mood": 4}, "2": {"comms": 3, "mood": 2}},
            "m3": {"1": {"comms": 4, "mood": 5}}, "m4": {"1": {"comms": 1, "mood": 1}}, "x": "junk"}
    r = ck.mood_results(data, {"m1": 1, "m2": 0, "m3": 1, "m4": 0})
    assert r["comms"] == [{"label": "4–5", "n": 2, "won": 100}, {"label": "1–3", "n": 2, "won": 0}]
    assert r["mood"][0]["n"] == 1 and r["players"][1]["high"] == {"label": "4–5", "n": 3, "won": 67}
    assert 2 not in r["players"]                                      # fewer than 3 answers
    assert ck.mood_results({}, {}) is None


def test_pages(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter", "roles": ["Entry"]}])
    GameStore(store.profile_dir(pa) / "stats" / "games.json").save({"version": 1, "games": {r["match_id"]: r for r in adv1ce_rows()}})
    store.add_team_log(tid, me.id, "strats", "Strat edited", "A split · Ascent · attack")
    page = a.get(f"/teams/{tid}/review-evening").data.decode()
    sec = page.split('id="agenda"', 1)[1].split("</section>", 1)[0]
    assert "Roles to talk about" in sec and "Lurker may fit better than Entry" in sec and "Strat edited: A split" in sec
    from nexus.stats import drills as dr
    assert set(dr.ROLE_DRILLS) == {"Entry", "Second entry", "Lurker", "Anchor", "Support", "Operator"}
    tabs = {"deaths", "hold", "attack", "track", "clear", "place", "entry", "retake", "postplant"}
    assert all(d[0] in tabs for v in dr.ROLE_DRILLS.values() for d in v)


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Reaction", "Too early", "High contrast", "Biggest swing", "You played them before", "Mood and comms against results",
              "Drills for your role:", "Tonight's agenda", "Roles to talk about", "What keeps coming back"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 55, 0)
    assert "## 5.55.0" in (ROOT / "CHANGELOG.md").read_text()
