"""5.136.0: one Start button for the aim trainer (stats/smartsession.py) and the high-score mode."""
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest
from helpers import add_profile, setup_admin

from nexus.stats import smartsession as sm
from nexus.stats import trainer as tr

ROOT = Path(__file__).parents[2]
JS = ROOT / "nexus/web/static/trainer.js"
H = {"Origin": "http://localhost"}


def _run(s, acc, k=None, t=None, d="2026-12-20", score=None):
    r = {"s": s, "score": score or 1000 * acc, "sec": 45, "t": t or time.time(), "d": d, "hits": int(40 * acc), "shots": 40, "acc": acc, "ms": 450}
    return dict(r, k=k) if k else r


def test_the_session_fills_the_time_and_mixes():
    for minutes in (10, 20, 45):
        p = sm.plan([], minutes)
        secs = sum(i["seconds"] + sm.PAUSE_S for i in p["items"])
        assert minutes * 60 - 60 < secs <= minutes * 60
        ids = [i["id"] for i in p["items"]]
        assert not any(a == b for a, b in zip(ids, ids[1:]))
        assert sum(x["rounds"] for x in p["skills"]) == sum(1 for i in p["items"] if i.get("k"))
        assert not {i["id"] for i in p["items"] if i.get("k")} & sm.UNSCALED


def test_the_weakest_skill_gets_most_and_the_best_is_kept_up():
    runs = [_run("flick_mid", 0.35)] * 5 + [_run("six_shot", 0.9)] * 5 + [_run("onetap_heads", 0.6)] * 5
    p = sm.plan(runs, 20)
    assert p["skills"][0]["id"] == "flicks" and p["skills"][0]["share"] >= 55
    assert p["skills"][2]["id"] == "switching" and p["skills"][2]["why"] == "to keep it up"
    # trained a lot on the last two days: another skill gets its turn
    lately = [_run("flick_mid", 0.55, k=[1.0, 1.0], d=d) for d in ("2026-12-19", "2026-12-20") for _ in range(4)]
    before = next(x for x in sm.order_skills(runs) if x["id"] == "flicks")["prio"]
    assert next(x for x in sm.order_skills(runs + lately) if x["id"] == "flicks")["prio"] < before


def test_a_scenario_starts_where_you_left_off():
    assert sm.start_k([], "flick_mid", 0.75) == [1.0, 1.0]
    k = sm.start_k([_run("flick_mid", 0.95, k=[0.8, 1.1])], "flick_mid", 0.75)
    assert k[0] < 0.8 and k[1] > 1.1                                         # went well: harder than last time
    same = [_run("flick_mid", 0.75, k=[0.8, 1.1])]
    assert sm.start_k(same, "flick_mid", 0.75) == [0.8, 1.1]
    high = same + [_run("flick_mid", 0.5)]                                   # a high-score run doesn't change the level
    assert sm.start_k(high, "flick_mid", 0.75) == [0.8, 1.1]
    old = [_run("flick_mid", 0.75, k=[0.8, 1.1], t=time.time() - 30 * 86400)]
    assert sm.start_k(old, "flick_mid", 0.75)[0] > 0.8                       # after a month: a step easier
    assert sm.next_k([0.6, 1.35], 1.0, 0.75) == [0.6, 1.35]                  # never past the limits


def test_when_to_stop_and_how_long_next_time():
    assert sm.fade([1.0] * 12) is None and sm.fade([1.0] * 5) is None
    assert sm.fade([1.0] * 10 + [0.7] * 4) == 10
    x = sm.clean_session({"planned": 20, "of": 25, "values": [1.0] * 16 + [0.6] * 4})
    assert x["fade"] and 10 < x["fade"] < 14                                 # noticed as soon as it shows
    good = sm.clean_session({"planned": 20, "of": 25, "values": [1.0] * 25})
    assert good["fade"] is None
    assert sm.suggest_minutes([])["minutes"] == sm.suggest_minutes([good])["minutes"] == 20
    assert sm.suggest_minutes([good, good]) == {"minutes": 23, "why": "longer", "from": 2}
    assert sm.suggest_minutes([x, x, x])["minutes"] == round(x["fade"]) and sm.suggest_minutes([x, x, x])["why"] == "fade"
    left = sm.clean_session({"planned": 45, "of": 58, "values": [1.0] * 6})  # stopped early for another reason: doesn't count
    assert sm.suggest_minutes([left, left, left])["minutes"] == 20
    assert sm.clean_session({"planned": 20, "of": 3, "values": [1.0] * 9}) is None
    assert sm.clean_session({"planned": 20, "of": 9, "values": ["x"]}) is None


def test_other_scenarios_when_it_does_not_help():
    a, b = sm.plan([], 20), sm.plan([], 20, not_helping={"flicks"})
    ids = lambda p: {i["id"] for i in p["items"] if i.get("skill") == "flicks"}  # noqa: E731
    assert ids(a) != ids(b) and "doesn't show in your matches" in b["skills"][0]["why"]


def test_high_score_picks_what_is_close_and_plays_normal_size():
    runs = [_run("six_shot", 0.8, score=x) for x in (3000, 2950, 2990)] + [_run("flick_mid", 0.6, score=x) for x in (2000, 900, 800, 850, 700, 900)]
    p = sm.push(runs, 1)
    assert [i["id"] for i in p["items"]] == ["six_shot"] * 3 and p["items"][0]["best"] == 3000
    assert all("k" not in i for i in sm.push(runs)["items"]) and len(sm.push(runs)["items"]) == 9
    assert p["items"][0]["seconds"] == tr.SCENARIOS["six_shot"]["seconds"]   # full rounds, so scores compare


def test_adaptive_rounds_never_set_a_best():
    r = tr.clean_run({"scenario": "six_shot", "score": 5000, "seconds": 40, "hits": 30, "shots": 40, "k": [1, 1], "smart": True})
    assert r["k"] == [1, 1]
    assert next(x for x in tr.summary([r]) if x["id"] == "six_shot")["best"] is None
    assert "k" not in tr.clean_run({"scenario": "six_shot", "score": 5000, "seconds": 45, "hits": 30, "shots": 40, "k": [1, 1]})


def test_page_and_session_route(app):
    c = setup_admin(app)
    pid = add_profile(c)
    page = c.get(f"/profiles/{pid}/trainer").get_data(as_text=True)
    assert 'id="tr-smart-go"' in page and 'data-plan="push"' in page and 'id="tr-more" >' in page
    assert 'id="tr-more" open>' in c.get(f"/profiles/{pid}/trainer?plan=warmup").get_data(as_text=True)    # links from the Aim page
    body = {"planned": 20, "of": 25, "values": [1.0] * 25, "score": 9000}
    for _ in range(2):
        r = c.post(f"/profiles/{pid}/trainer/session", json=body, headers=H)
    assert r.get_json()["next"]["minutes"] == 23
    assert '<option value="23" selected>' in c.get(f"/profiles/{pid}/trainer").get_data(as_text=True)
    assert c.post(f"/profiles/{pid}/trainer/session", json={"planned": 20}, headers=H).status_code == 400
    assert c.post(f"/profiles/{pid}/trainer/setup", json={"goal": "hard"}, headers=H).get_json()["setup"]["goal"] == "hard"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_browser_and_server_use_the_same_rules():
    js = JS.read_text()
    i = js.index("  function nextK(")
    part = js[i:js.index("  async function sendSmart")]
    vals = [[1.0] * 10 + [0.7] * 4, [1.0] * 14, [0.5, 0.5] + [1.0] * 8 + [0.84] * 4]
    ks = [([1.0, 1.0], g / 20) for g in range(21)] + [([0.61, 1.34], 1.0), ([1.39, 0.76], 0.0)]
    code = ("const clamp=(v,a,b)=>Math.min(b,Math.max(a,v));" + part + f"console.log(JSON.stringify([{json.dumps(ks)}.map(([k,g])=>"
            "{const r=nextK({size:k[0],speed:k[1]},g,0.75);return [r.size,r.speed]})," + json.dumps(vals) + ".map(fadedAt)]))")
    got, faded = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
    for (k, g), r in zip(ks, got):
        assert sm.next_k(k, g, 0.75) == pytest.approx(r, abs=0.001), (k, g)
    assert faded == [sm.fade(v) is not None for v in vals]


def test_german():
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text(encoding="utf-8"))
    js = JS.read_text()
    for k in ("Stop here", "Keep going", "See how it went", "Done for today.", "You held your levels today."):
        assert k in de and k in js
    for v in (*sm.GOAL_NAMES.values(), "your rating here: 42"):
        assert re.sub(r"\d+", "#", v) in de, v
