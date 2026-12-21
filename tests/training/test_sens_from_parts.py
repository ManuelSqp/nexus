"""5.133.1: the sens finder's result comes from its parts. A 15-minute test said 0.198 while every part said
between 0.222 and 0.458: the result was a separate curve through the whole round's score (all points × the whole
round's accuracy), which can point elsewhere than every part, and without a top fell back to one lucky round.
Now it's the top of the parts' average curve: between the lowest and the highest part, with a real range."""
import math

from nexus.stats import trainer as tr

PARTS = {"fc": 0.351, "ff": 0.458, "fm": 0.222, "tj": 0.319, "tr": 0.222, "ts": 0.255}   # the test in the report


def _q(s, best):                                          # 0..1, best at `best`, falls off in ln(sens)
    return max(0.05, 1 - 1.5 * math.log(s / best) ** 2)


def _session(base=0.307, total_best=0.19):
    """A 15-minute test: round 1 around your sens, round 2 around round 1's best (here low: 0.2), twice; the parts as
    in the report, the whole round's score (click and tracking) best at `total_best`."""
    order = [base] + [base * f for f in (0.65, 0.75, 0.87, 1, 1.15, 1.3, 1.5)]
    order += [0.2 * f for f in (0.88, 0.93, 0.97, 1.03, 1.07, 1.12)] * 2 + [base]
    tests = []
    for i, s in enumerate(order):
        parts = {k: (round(1000 * _q(s, b), 1) if not k.startswith("t") else round(0.8 * _q(s, b), 3)) for k, b in PARTS.items()}
        tests.append({"sens": round(s, 4), "i": i, "click": round(3000 * _q(s, total_best), 1),
                      "track": round(0.7 * _q(s, total_best), 3), "parts": parts})
    return tr.clean_sens_session({"base": base, "mode": "standard", "tests": tests})


def test_result_lies_between_the_parts():
    s = _session()
    old = tr._best_total(tr._points(s), [1.0] * len(s["tests"]),
                         min(math.log(t["sens"]) for t in s["tests"]), max(math.log(t["sens"]) for t in s["tests"]))
    assert math.exp(old[0]) < min(PARTS.values())                     # the old way: below every part (the bug)
    rec = tr.recommend([s])
    parts = rec["parts"]
    for k, want in PARTS.items():                                     # each part still finds its own sens
        assert abs(parts[k] - want) < 0.02, (k, parts[k])
    assert min(parts.values()) <= rec["sens"] <= max(parts.values())
    assert rec["low"] < rec["sens"] < rec["high"]                     # a range, not "0.307–0.307"
    assert rec["curve"] and max(rec["curve"], key=lambda c: c[1])[0] == rec["sens"] or abs(
        max(rec["curve"], key=lambda c: c[1])[0] - rec["sens"]) < 0.02  # the chart's top is the result


def test_one_part_without_a_top_pulls_only_to_its_end():
    s = _session()
    for t in s["tests"]:                                              # far flicks: the higher the better, no top
        t["parts"]["ff"] = round(1000 * t["sens"], 1)
    rec = tr.recommend([s])
    assert rec["parts"]["ff"] == round(max(t["sens"] for t in s["tests"]), 3)
    others = [v for k, v in rec["parts"].items() if k != "ff"]
    assert min(others) <= rec["sens"] <= rec["parts"]["ff"]


def test_old_tests_without_parts_still_work():
    s = _session()
    for t in s["tests"]:
        t.pop("parts")
    rec = tr.recommend([s])
    assert abs(rec["sens"] - 0.2) < 0.03 and rec["parts"] == {}       # the one-curve way, as before


def test_sessions_with_and_without_parts_together():
    old = _session(total_best=0.3)
    for t in old["tests"]:
        t.pop("parts")
    rec = tr.recommend([_session(), old])
    assert min(PARTS.values()) - 0.01 <= rec["sens"] <= max(PARTS.values()) and rec["sessions"] == 2
