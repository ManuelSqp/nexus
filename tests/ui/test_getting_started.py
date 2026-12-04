"""5.1: getting started on the home page, keyboard shortcuts, printing, phones."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from helpers import add_profile, setup_admin  # noqa: E402,F401

from nexus import docstore as ds  # noqa: E402
from nexus.stats import onboarding as ob  # noqa: E402

STATIC = Path(__file__).resolve().parents[2] / "nexus" / "web" / "static"


def test_onboarding_card():
    urls = {s[0]: "/" + s[0] for s in ob.STEPS}
    facts = {"player": True, "key": None, "team": False, "app": False, "notify": False, "report": False, "practice": True}
    c = ob.card(facts, urls, False)
    assert c["total"] == 6 and c["done"] == 2 and c["next"] == "team" and c["pct"] == 33
    assert "key" not in [s["id"] for s in c["steps"]] and c["steps"][0]["url"] == "/player"
    assert ob.card(facts, urls, True) is None
    assert ob.card({k: True for k in urls}, urls, False) is None


def test_home_shortcuts_print(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    page = c.get("/").data.decode()
    assert 'id="onboard"' in page and "Add your player" in page and "Add the HenrikDev API key" in page
    pid = add_profile(c)
    page = c.get("/").data.decode()
    assert re.search(r'class="done[^"]*">\s*<span class="ck" aria-hidden="true">✓</span>\s*<span><a href="/profiles/new">Add your player', page)
    assert f'href="/profiles/{pid}/today">Do a first practice session' in page
    m = re.search(r'<script type="application/json" id="kbmap"[^>]*>(.*?)</script>', page, re.S)
    keys = {k for k, _ in json.loads(m.group(1))}
    assert {"h", "t", "r"} <= keys and f'data-pid="{pid}"' in page
    uid = store.user_by_name("manuel").id
    tid = store.create_team(uid, "Squad")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter"}])
    page = c.get(f"/teams/{tid}").data.decode()
    keys = {k for k, _ in json.loads(re.search(r'id="kbmap"[^>]*>(.*?)</script>', page, re.S).group(1))}
    assert {"w", "v", "b", "e"} <= keys and len(keys) == len(set(keys))
    assert c.post("/onboarding/hide").status_code == 302
    assert 'id="onboard"' not in c.get("/").data.decode()
    assert "Getting started" in c.get("/account").data.decode()
    c.post("/onboarding/hide", data={"show": "1"})
    assert 'id="onboard"' in c.get("/").data.decode()
    assert "data-own-keys" in c.get(f"/teams/{tid}/match").data.decode()
    ui = (STATIC / "ui.js").read_text()
    assert "Keyboard shortcuts" in ui and "kbmap" in ui and "data-own-keys" in ui
    css = (STATIC / "app.css").read_text()
    assert "@media print" in css and ".kbhelp" in css
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 1, 0)


def test_shortcut_addresses_and_drill_cards():
    ui = (STATIC / "ui.js").read_text()
    assert "location.href = hit" not in ui and "location.assign(to)" in ui          # CodeQL: no address from the page
    tpl = (STATIC.parent / "templates" / "team_practice.html").read_text()
    assert ".pdr .pi{display:block" in tpl


def test_quiz_several_answers(app):  # noqa: F811 (fixture)
    from nexus.stats import rolequiz as rq
    assert rq.picks([1, 1, 9, "x", True, 0], 4) == [1, 0] and rq.picks(2, 4) == [2]
    one, both = rq.lean({"start": 0}), rq.lean({"start": [0, 3]})                 # Entry 3 / Support 3
    assert one["Entry"] == 100 and both["Entry"] == 50 and both["Support"] == 50
    c = setup_admin(app)
    pid = add_profile(c)
    url = f"/profiles/{pid}/role-quiz"
    _st = app.extensions["nexus"]["store"]                                              # 5.3.2: only the player himself
    _st.update_user(_st.user_by_name("manuel").id, display_name="adv1ce#LFT")
    c.post(url, data={"act": "start"})
    page = c.get(url).data.decode()
    assert 'type="checkbox" name="a"' in page and "Tick one, or several" in page
    qid = re.search(r'name="q" value="([^"]+)"', page).group(1)
    c.post(url, data={"act": "answer", "q": qid, "a": ["0", "2"]})
    store = app.extensions["nexus"]["store"]
    sr = app.extensions["nexus"]["stats"]
    run = ds.read(sr.games(pid).path.parent / "role_quiz.json")["run"]
    assert run["answers"][qid] == [0, 2] and "Question 2 of 20" in c.get(url).data.decode() and store
