"""5.162.0: the second sens finder, by feel: the PSA method ("perfect sensitivity approximation"), known from guides and
calculators for shooters. Seven steps: play one sens below and one above, take the one that feels better, go halfway
towards it, and try again closer together (50 % away at first, 5 % at the end).

Nexus adds three things: both are played blind and in random order, "no difference" is an answer (the middle stays),
and each round is scored in the background, so the result can say whether you also aimed better with what you picked.
It's kept apart from the measuring sens finder (stats/trainer.py recommend): feeling never changes that result."""
from __future__ import annotations

import math
import time
from datetime import date

from .trainer import SENS_KEEP_DAYS, _num

STEPS = (0.5, 0.5, 0.4, 0.3, 0.2, 0.1, 0.05)      # how far below and above the middle each step tries
PICKS = ("low", "high", "same")
MAX_RESULTS = 60
LATEST = 5                                        # the newest results that are averaged


def pair(middle: float, step: int) -> tuple[float, float]:
    return middle * (1 - STEPS[step]), middle * (1 + STEPS[step])


def result(base: float, picks: list[str]) -> float:
    """The sens the picks lead to: after each one the middle goes halfway to the picked sens."""
    m = base
    for i, p in enumerate(picks):
        if p != "same":
            m = (m + pair(m, i)[p == "high"]) / 2
    return m


def clean(d) -> dict | None:
    """A finished test from the page: {base, picks: seven of PICKS, scores: [[low, high] 0..1]} -> what's kept. The
    result is worked out here from the picks."""
    if not isinstance(d, dict):
        return None
    base, picks, scores = _num(d.get("base"), 0.01, 20, 4), d.get("picks"), d.get("scores")
    if base is None or not isinstance(picks, list) or len(picks) != len(STEPS) or any(p not in PICKS for p in picks):
        return None
    out = {"base": base, "picks": picks, "sens": round(result(base, picks), 3), "t": time.time(), "d": date.today().isoformat()}
    if isinstance(scores, list) and len(scores) == len(STEPS):
        same = of = 0
        for p, s in zip(picks, scores):
            lo, hi = (_num(v, 0, 1, 4) for v in s) if isinstance(s, list) and len(s) == 2 else (None, None)
            if p == "same" or lo is None or hi is None or lo == hi:
                continue
            of += 1
            same += (hi > lo) == (p == "high")
        out["aim"] = [same, of]
    return out


def summary(results: list[dict], now: float | None = None) -> dict | None:
    """The newest LATEST results of the last 90 days together: {sens, low, high, n, last: [{sens, d}]}, newest first."""
    now = now or time.time()
    xs = sorted((r for r in results if now - r.get("t", 0) <= SENS_KEEP_DAYS * 86400), key=lambda r: -r["t"])[:LATEST]
    if not xs:
        return None
    vals = [r["sens"] for r in xs]
    return {"sens": round(math.exp(sum(math.log(v) for v in vals) / len(vals)), 3), "low": min(vals), "high": max(vals),
            "n": len(xs), "aim": xs[0].get("aim"), "last": [{"sens": r["sens"], "d": ".".join(reversed(r["d"].split("-")))} for r in xs]}


def compare(felt: dict | None, measured: dict | None) -> str:
    """"agree" when the felt sens is inside what the sens finder says works about as well, "differ", or "" (one missing)."""
    if not felt or not measured:
        return ""
    return "agree" if measured["low"] <= felt["sens"] <= measured["high"] else "differ"


# ---- in VALORANT itself: Nexus says which two sens values to type in, you play them in the Range and say which felt
# better. The test under way is kept on the server ("psa_live"), so it can be started on the PC and gone on with on a phone.
LIVE_HOURS = 12


def live_start(base, first: str) -> dict | None:
    base = _num(base, 0.05, 10, 4)
    return {"base": base, "picks": [], "first": first, "t": time.time()} if base is not None else None


def live_view(live, now: float | None = None) -> dict | None:
    """What the page shows: {step (1..7), of, a, b (the two sens values as typed into VALORANT), done: [{a, b, pick}]}.
    None: no test under way (or one older than LIVE_HOURS)."""
    if not isinstance(live, dict) or (now or time.time()) - live.get("t", 0) > LIVE_HOURS * 3600:
        return None
    i, m = len(live["picks"]), result(live["base"], live["picks"])
    lo, hi = pair(m, i)
    a, b = (lo, hi) if live["first"] == "low" else (hi, lo)
    done = []
    for k, p in enumerate(live["picks"]):
        x = pair(result(live["base"], live["picks"][:k]), k)
        done.append({"low": round(x[0], 3), "high": round(x[1], 3), "pick": p})
    return {"step": i + 1, "of": len(STEPS), "base": live["base"], "a": round(a, 3), "b": round(b, 3), "done": done}


def live_pick(live: dict, answer: str, step: int, first: str) -> dict | None:
    """answer: "a", "b" (the first or second one shown), "same" or "back". step: the step the page showed; an answer to
    another one (a double click, an old tab) changes nothing. -> the finished result after the last step, else None."""
    if step != len(live["picks"]) + 1:
        return None
    if answer == "back":
        del live["picks"][-1:]
    elif answer in ("a", "b", "same"):
        other = "high" if live["first"] == "low" else "low"
        live["picks"].append({"a": live["first"], "b": other, "same": "same"}[answer])
    live.update(first=first, t=time.time())
    return clean({"base": live["base"], "picks": live["picks"]}) if len(live["picks"]) == len(STEPS) else None
