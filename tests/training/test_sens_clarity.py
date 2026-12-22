"""5.137.0: the sens finder says how sure it is: a range per part, tests that couldn't tell the sens values apart count
half, and the unclear parts can be tested again on their own."""
import math
import random
import time

from helpers import add_profile, setup_admin
from test_sens_from_parts import _session

from nexus.stats import trainer as tr

DAY = 86400


def _noisy(seed: int, t: float, noise: float = 1.0):
    """A test where chance decides: every part's score is random, whatever the sens."""
    rnd = random.Random(seed)
    s = _session()
    s["t"] = t
    for x in s["tests"]:
        x["parts"] = {k: round(500 + 450 * noise * (rnd.random() - 0.5), 1) if not k.startswith("t")
                      else round(0.5 + 0.45 * noise * (rnd.random() - 0.5), 3) for k in x["parts"]}
    return s


def test_a_clear_test_counts_in_full_and_a_noisy_one_half():
    now = time.time()
    clear = _session()
    lo, hi = tr.sens_range(clear)
    assert hi / lo < 1.1 and not tr._unclear(clear) and tr._weight(clear) == 2
    noisy = [_noisy(i, now - i) for i in range(12)]
    assert sum(tr._unclear(s) for s in noisy) >= 7                    # chance alone: mostly unclear
    bad = next(s for s in noisy if tr._unclear(s))
    assert tr._weight(bad) == 1
    r = tr.recommend([clear, bad])
    assert r["unclear"] == 1
    assert abs(math.log(r["sens"] / tr.recommend([clear])["sens"])) < 0.2


def test_each_part_has_a_range_around_its_value():
    r = tr.recommend([_session()])
    for k, v in r["parts"].items():
        i = r["part_info"][k]
        assert i["low"] <= v <= i["high"] and i["sure"] in ("clear", "rough")
    assert tr.retest(r["part_info"]) == []


def test_parts_that_disagree_from_day_to_day_are_unclear():
    now = time.time()
    a, b = _session(), _session()
    a["t"], b["t"] = now - 2 * DAY, now - DAY
    for x in a["tests"]:
        x["parts"]["tr"] = round(max(0.05, 0.9 - 2 * math.log(x["sens"] / 0.18) ** 2), 3)
    for x in b["tests"]:
        x["parts"]["tr"] = round(max(0.05, 0.9 - 2 * math.log(x["sens"] / 0.45) ** 2), 3)
    r = tr.recommend([a, b])
    assert r["part_info"]["tr"]["sure"] == "unclear" and "tr" in tr.retest(r["part_info"])
    assert len(tr.retest({k: {"low": 0.1, "high": 0.4, "sure": "unclear"} for k in "abcde"})) == 3


def test_the_best_at_the_end_says_or_higher():
    s = _session()
    for x in s["tests"]:
        x["parts"]["ff"] = round(1000 * x["sens"], 1)
    assert tr.recommend([s])["part_info"]["ff"]["edge"] == "higher"


def test_testing_parts_again_does_not_use_up_a_latest_test():
    now = time.time()
    old, new, again = _session(), _session(), _session()
    old["t"], new["t"], again["t"] = now - 9 * DAY, now - 3 * DAY, now - DAY
    again["mode"] = "parts"
    ss, _ = tr.pick_last([old, new, again], None, 1)
    assert ss == [new, again]
    assert tr.clean_sens_session({"base": 0.3, "mode": "parts", "tests": again["tests"]})["mode"] == "parts"


def test_page_and_answer(app):
    c = setup_admin(app)
    pid = add_profile(c)
    H = {"Origin": "http://localhost"}
    s = _session()
    r = c.post(f"/profiles/{pid}/trainer/sens", json={"base": s["base"], "mode": "standard", "tests": s["tests"]}, headers=H).get_json()
    assert r["unclear"] is False and r["range"][0] < r["range"][1]
    for i in range(3):
        n = _noisy(i, 0)
        c.post(f"/profiles/{pid}/trainer/sens", json={"base": n["base"], "mode": "standard", "tests": n["tests"]}, headers=H)
    page = c.get(f"/profiles/{pid}/trainer").get_data(as_text=True)
    assert "they count half" in page and "Which sens each part likes" in page
