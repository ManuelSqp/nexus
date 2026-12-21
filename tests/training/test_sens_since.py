"""5.134.0: the sens finder shows since when its result is what it is ("Unchanged since 07.12.2026 (14 days) ·
before 0.310 · last sens test 20.12.2026"), worked out from the saved tests and scenario runs, no history kept."""
import json
import time
from pathlib import Path

from helpers import add_profile, setup_admin
from test_sens_from_parts import _session

from nexus.stats import trainer as tr

ROOT = Path(__file__).parents[2]
DAY = 86400


def _at(t, **kw):
    s = _session(**kw)
    s["t"] = t
    return s


def test_since_the_last_change():
    now = time.time()
    a = _at(now - 20 * DAY)                                          # result after a: x
    b = _at(now - 10 * DAY, total_best=0.3)                          # parts the same: result stays x
    r = tr.since([a, b], None, now=now)
    assert abs(r["since"] - a["t"]) < 1 and r["before"] is None
    assert abs(r["last_test"] - b["t"]) < 1
    c = _at(now - 2 * DAY)
    for t in c["tests"]:                                             # a test that moves it: far flicks much higher
        t["parts"]["ff"] = round(1000 * t["sens"], 1)
    r2 = tr.since([a, b, c], None, now=now)
    assert abs(r2["since"] - c["t"]) < 1 and r2["before"] == tr.recommend([a, b], now=b["t"])["sens"]
    assert tr.recommend([a, b, c], now=now)["sens"] != r2["before"]


def test_scenario_runs_count_per_day_when_turned_on():
    now = time.time()
    a = _at(now - 20 * DAY)
    runs = [{"s": "six_shot", "sens": sv, "score": sc, "t": now - 3 * DAY + i}
            for i, (sv, sc) in enumerate([(0.2, 900), (0.25, 1000), (0.46, 300)] * 3)]
    with_runs = tr.since([a], runs, now=now)
    without = tr.since([a], None, now=now)
    assert abs(without["since"] - a["t"]) < 1
    if tr.recommend([a], now=now, runs=runs)["sens"] != tr.recommend([a], now=now)["sens"]:
        assert with_runs["since"] > a["t"]                                   # the runs' day changed it


def test_the_page_shows_it(app):
    c = setup_admin(app)
    pid = add_profile(c)
    H = {"Origin": "http://localhost"}
    s = _session()
    assert c.post(f"/profiles/{pid}/trainer/sens", json={"base": s["base"], "mode": "standard", "tests": s["tests"]},
                  headers=H).status_code == 200
    page = c.get(f"/profiles/{pid}/trainer").get_data(as_text=True)
    assert 'class="small muted mb2 tr-since"' in page and "Changed today" in page and "last sens test" in page


def test_texts():
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text(encoding="utf-8"))
    for k in ("Changed today", "Unchanged since # (# day)", "Unchanged since # (# days)", "before #", "last sens test #"):
        assert k in de and "ß" not in de[k], k


def test_no_steps_when_your_sens_is_in_the_range():
    """5.134.1: your 0.35 inside "0.203–0.438 works about as well" said "That's -16% from your 0.35, change it in
    steps": now it says no need to change; outside the range the steps stay."""
    assert tr.sens_step(0.35, 0.294, 0.203, 0.438) == {"change": -0.16, "steps": [], "in_range": True}
    out = tr.sens_step(0.5, 0.294, 0.203, 0.438)
    assert not out.get("in_range") and len(out["steps"]) > 1 and out["steps"][-1] == 0.294
    assert tr.sens_step(0.4, 0.3)["steps"][-1] == 0.3                 # without a range: as before


def test_the_page_says_no_need_to_change(app):
    c = setup_admin(app)
    pid = add_profile(c)
    H = {"Origin": "http://localhost"}
    s = _session()
    c.post(f"/profiles/{pid}/trainer/sens", json={"base": s["base"], "mode": "standard", "tests": s["tests"]}, headers=H)
    c.post(f"/profiles/{pid}/trainer/setup", json={"sens": 0.3}, headers=H)            # inside 0.25–0.34
    page = c.get(f"/profiles/{pid}/trainer").get_data(as_text=True)
    assert "no need to change it" in page and "Change it in steps" not in page
    c.post(f"/profiles/{pid}/trainer/setup", json={"sens": 0.6}, headers=H)            # outside
    page = c.get(f"/profiles/{pid}/trainer").get_data(as_text=True)
    assert "no need to change it" not in page and "Change it in steps" in page


def test_only_the_latest_tests_count():
    """5.135.0: choose how many of the latest sens tests count (all of 90 days, 10, 5, 3, 1); scenario runs only
    since the oldest of them."""
    now = time.time()
    old = [_at(now - (30 - k) * DAY) for k in range(4)]
    new = _at(now - DAY)
    for t in new["tests"]:                                           # the newest test: far flicks much higher
        t["parts"]["ff"] = round(1000 * t["sens"], 1)
    runs = [{"s": "six_shot", "sens": 0.3, "score": 900, "t": now - 25 * DAY},
            {"s": "six_shot", "sens": 0.3, "score": 900, "t": now - 2 * DAY / 3}]
    ss, rs = tr.pick_last(old + [new], runs, 1)
    assert ss == [new] and [r["t"] for r in rs] == [runs[1]["t"]]
    assert tr.pick_last(old + [new], runs, 0) == (old + [new], runs)
    assert tr.pick_last(old + [new], None, 10) == (old + [new], None)
    one = tr.recommend(*tr.pick_last(old + [new], None, 1))
    assert one["sessions"] == 1 and one["sens"] == tr.recommend([new])["sens"] != tr.recommend(old + [new])["sens"]
    r = tr.since(old + [new], None, now=now, last=1)                 # with only the latest: it changed at that test
    assert abs(r["since"] - new["t"]) < 1


def test_the_choice_is_saved_and_shown(app):
    c = setup_admin(app)
    pid = add_profile(c)
    H = {"Origin": "http://localhost"}
    for _ in range(3):
        s = _session()
        c.post(f"/profiles/{pid}/trainer/sens", json={"base": s["base"], "mode": "standard", "tests": s["tests"]}, headers=H)
    page = c.get(f"/profiles/{pid}/trainer").get_data(as_text=True)
    assert "Your sens by 3 tests" in page and 'value="0" aria-pressed=true' in page
    assert c.post(f"/profiles/{pid}/trainer/sens-last", data={"n": "1"}, headers=H).status_code == 302
    page = c.get(f"/profiles/{pid}/trainer").get_data(as_text=True)
    assert "Your sens by your latest 1 of 3 tests" in page and 'value="1" aria-pressed=true' in page
    assert c.post(f"/profiles/{pid}/trainer/sens-last", data={"n": "7"}, headers=H).status_code == 400
