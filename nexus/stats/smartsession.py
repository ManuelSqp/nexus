"""5.136.0: one Start button for the aim trainer: you pick the time, Nexus builds the session.

- **What**: a short warm-up, then about 60% of the rounds on the skill that needs it most (lowest rating, what your
  matches show, less when you trained it on your last days), 25% on the next one and 15% keeping up your best one.
- **How hard**: every scenario remembers its level (target size and speed) from the last adaptive round and starts there
  next time. Each round aims for your goal (hit 3 of 4 unless you chose otherwise).
- **Order**: the scenarios are mixed, never the same one twice in a row.
- **How long**: starts at 20 minutes and learns: where your results usually drop (fade()), or a bit longer each time
  they don't.
- **Different scenarios when it doesn't help**: a skill that you trained for weeks without its match number moving
  (stats/trainingeffect.py) gets scenarios from further up its ladder.

And the other way to play: push() for the high score. Normal size and speed, full rounds, three tries each."""
from __future__ import annotations

import math
import time

from . import trainer as tr

GOALS = {"easy": 0.85, "normal": 0.75, "hard": 0.6}      # the share you should hit; "normal" (3 of 4) by default
GOAL_NAMES = {"easy": "Comfortable · hit 17 of 20", "normal": "Challenging · hit 3 of 4", "hard": "Very hard · hit 3 of 5"}
TRACK = 1.5                  # time on target counts 1.5 times: 50% on a moving target is about as hard as 75% hits
SIZE, SPEED = (0.6, 1.4), (0.75, 1.35)
MINUTES = (10, 15, 20, 25, 30, 45)
DEFAULT_MIN, MIN_MIN, MAX_MIN = 20, 8, 45
ROUND_S, PAUSE_S = 40, 5
UNSCALED = {"grid", "headline", "micro"}                  # fixed scenarios: no harder or easier copy (trainer.js scaled)
UP = 118                     # from this level on, a scenario is learned: the session moves up the ladder
STALE_DAYS = 14              # after a break this long you start one step easier
FOCUS = {"crosshair": "onetap", "micro": "micro", "peeking": "peeks", "flicks": "flicks", "reaction": "reaction"}
KEEP_SESSIONS = 60


def rate(r: dict) -> float | None:
    """How much of a round worked, 0..1, comparable between clicking and tracking (as trainer.js rateOf)."""
    if "on" in r:
        return min(1.0, r["on"] * TRACK)
    if "acc" not in r:
        return None
    if r.get("hits", 0) < 3:
        return 0.0
    if "escaped" in r or "body" in r:
        return r["hits"] / (r["hits"] + r.get("escaped", 0) + r.get("body", 0))
    return r["acc"]


def next_k(k: list[float], got: float, goal: float) -> list[float]:
    """The next round's [size, speed]: within 5 points of the goal it stays, else up to 8% smaller and 6% faster (or
    bigger and slower), the further off the more (as trainer.js nextK)."""
    d = got - goal
    if abs(d) <= 0.05:
        return list(k)
    s = math.copysign(min(1.0, abs(d) / 0.2), d)
    return [round(min(max(k[0] * (1 - 0.08 * s), SIZE[0]), SIZE[1]), 3),
            round(min(max(k[1] * (1 + 0.06 * s), SPEED[0]), SPEED[1]), 3)]


def level(k: list[float]) -> int:
    """One number for how hard: 100 is the scenario as it is in the library."""
    return round(100 * (k[1] / k[0]) ** 0.5)


def start_k(runs: list[dict], sid: str, goal: float, now: float | None = None) -> list[float]:
    """Where a scenario starts: after its last adaptive round, else one step from normal by its last normal run."""
    now = now or time.time()
    mine = [r for r in runs if r["s"] == sid]
    ad = [r for r in mine if r.get("k")]
    r = ad[-1] if ad else mine[-1] if mine else None
    if r is None:
        return [1.0, 1.0]
    k = list(r.get("k") or [1.0, 1.0])
    got = rate(r)
    if got is not None:
        k = next_k(k, got, goal)
    if now - r.get("t", now) > STALE_DAYS * 86400:
        k = next_k(k, goal - 0.2, goal)
    return k


def order_skills(runs: list[dict], need: list[dict] | None = None, extra: dict | None = None) -> list[dict]:
    """The skills, the one to train most first: [{id, name, rating, why}]. The last item is the one to keep up."""
    ratings = tr.skill_ratings(runs, extra)
    wanted: dict[str, dict] = {}
    for x in need or []:
        for f in x["focus"]:
            if f in FOCUS and FOCUS[f] not in wanted:
                wanted[FOCUS[f]] = x
    days = sorted({r["d"] for r in runs if r.get("k") and r.get("d")})[-2:]
    out = []
    for sk, v in ratings.items():
        rated = v["rating"] is not None and v["runs"] >= tr.WARMUP_MIN_RUNS
        w = wanted.get(sk)
        lately = sum(1 for d in days if sum(1 for r in runs if r.get("d") == d and r.get("k") and sk in tr.skill_of(r["s"])) >= 4)
        # not rated yet: in the middle, so it gets its turn without pushing out what's known to be weak
        prio = (100 - v["rating"] if rated else 45) + (4 * w["weight"] if w else 0) - 7 * lately
        why = (w["why"] if w else f"your rating here: {v['rating']}" if rated else "not rated yet: a few rounds show where you are")
        out.append({"id": sk, "name": v["name"], "rating": v["rating"] if rated else None, "prio": prio, "why": why})
    out.sort(key=lambda x: (-x["prio"], x["id"]))
    return out


def _scenarios(sk: str, n: int, runs: list[dict], ks: dict, extra: dict | None, further: bool, taken: set) -> list[str]:
    """n scenarios of a skill around where you are on its ladder, the ones you played longest ago first."""
    ladder = [s for s in tr.SKILLS[sk]["ladder"] if s in tr.SCENARIOS and s not in UNSCALED]
    for cid, c in (extra or {}).items():
        if c.get("skill") == sk:
            ladder.insert(max((i + 1 for i, s in enumerate(ladder) if tr.SCENARIOS.get(s, {}).get("level", 2) <= c.get("level", 2)),
                              default=0), cid)
    pos = next((i for i, s in enumerate(ladder) if level(ks[s]) < UP), len(ladder) - 1)
    if further:
        pos += 2
    pos = max(0, min(pos, len(ladder) - n - 1))
    last = {r["s"]: r.get("t", 0) for r in runs}
    window = [s for s in ladder[pos:pos + n + 2] if s not in taken] or ladder[pos:pos + n + 2]
    return sorted(window, key=lambda s: last.get(s, 0))[:n]


def _mix(counts: list[tuple[str, str, int]]) -> list[tuple[str, str]]:
    """[(scenario, skill, rounds)] -> the order: every scenario spread evenly over the session, never the same one
    twice in a row when it can be avoided."""
    spots = sorted((((j + 0.5) / n + 0.001 * i, s, k) for i, (s, k, n) in enumerate(counts) for j in range(n)))
    out = [(s, k) for _, s, k in spots]
    for i in range(1, len(out)):
        if out[i][0] == out[i - 1][0]:                   # swap with the nearest later one that fits
            j = next((j for j in range(i + 1, len(out)) if out[j][0] != out[i][0]), None)
            if j is not None:
                out[i], out[j] = out[j], out[i]
    return out


def plan(runs: list[dict], minutes: int, goal: str = "normal", need: list[dict] | None = None,
         extra: dict | None = None, not_helping: set | None = None, now: float | None = None) -> dict:
    """The session: {kind: "smart", items: [{id, name, seconds, why, skill, k}], minutes, skills: [{name, share, why}]}.
    The first two items are the warm-up (no k: normal size, they don't count for the level)."""
    minutes = max(5, min(60, int(minutes)))
    g = GOALS.get(goal, GOALS["normal"])
    names = {**{k: v["name"] for k, v in tr.SCENARIOS.items()}, **{k: v["name"] for k, v in (extra or {}).items()}}
    ks = {s: start_k(runs, s, g, now) for s in names}
    sk = order_skills(runs, need, extra)
    warm = [{"id": s, "name": names[s], "seconds": 30, "why": "warm-up"} for s in ("grid_speed", "track_smooth")]
    n = max(5, (minutes * 60 - 2 * (30 + PAUSE_S)) // (ROUND_S + PAUSE_S))
    keep = max(1, round(n * 0.15))
    second = max(1, round(n * 0.25))
    main = n - keep - second
    rated = [x for x in sk[2:] if x["rating"] is not None]
    best = max(rated, key=lambda x: x["rating"]) if rated else sk[-1]
    parts = [(sk[0], main, 3 if main >= 6 else 2), (sk[1], second, 2 if second >= 4 else 1), (best, keep, 1)]
    counts, taken = [], set()
    for x, rounds, kinds in parts:
        ids = _scenarios(x["id"], kinds, runs, ks, extra, x["id"] in (not_helping or ()), taken)
        taken |= set(ids)
        counts += [(s, x["id"], rounds // len(ids) + (1 if i < rounds % len(ids) else 0)) for i, s in enumerate(ids)]
    items = warm + [{"id": s, "name": names[s], "seconds": ROUND_S, "why": tr.SKILLS[k]["name"].lower(), "skill": k,
                     "k": ks[s]} for s, k in _mix(counts)]
    skills = []
    for i, (x, rounds, _) in enumerate(parts):
        why = "to keep it up" if i == 2 and x["rating"] is not None else x["why"]
        if i < 2 and x["id"] in (not_helping or ()):
            why = "other scenarios than usual: so far the training doesn't show in your matches"
        skills.append({"id": x["id"], "name": x["name"], "rounds": rounds, "share": round(100 * rounds / n), "why": why})
    return {"kind": "smart", "name": "Your training", "minutes": minutes, "items": items, "skills": skills,
            "goal": g, "adaptive": True}


# ---------------------------------------------------------------- when to stop, and how long next time
def fade(values: list[float]) -> int | None:
    """The round from which you faded, or None. values: per round how well it went against that scenario's first round
    today (as trainer.js worth). Faded: the last four average under 85% of the rounds before (without the first two)."""
    if len(values) < 10:
        return None
    before, tail = values[2:-4], values[-4:]
    base = sum(before) / len(before)
    return len(values) - 4 if base > 0 and sum(tail) / 4 < 0.85 * base else None


def clean_session(d: dict) -> dict | None:
    """What the page sends at the end -> what's stored: {t, planned, n, of, fade (minutes, or None)}."""
    if not isinstance(d, dict) or not isinstance(d.get("values"), list):
        return None
    planned = tr._num(d.get("planned"), 5, 60, 0)
    of = tr._num(d.get("of"), 1, 120, 0)
    vals = [tr._num(v, 0, 20, 3) for v in d["values"][:120]]
    if planned is None or of is None or not vals or None in vals or len(vals) > of:
        return None
    at = None                                            # the first moment you faded, also when you played on
    for n in range(10, len(vals) + 1):
        f = fade(vals[:n])
        if f is not None:
            at = f
            break
    warm = 2 * (30 + PAUSE_S)
    return {"t": time.time(), "planned": int(planned), "n": len(vals), "of": int(of),
            "fade": None if at is None else round((warm + at * (ROUND_S + PAUSE_S)) / 60, 1)}


def suggest_minutes(sessions: list[dict]) -> dict:
    """How long the next session should be: {minutes, why, from}. The middle of your last six sessions that count: the
    minute you faded, or 3 more than planned when you didn't. Two sessions at least, else 20."""
    use = [s for s in sessions if s.get("fade") is not None or s["n"] >= 0.8 * s["of"]][-6:]
    if len(use) < 2:
        return {"minutes": DEFAULT_MIN, "why": "start", "from": len(use)}
    vals = sorted(s["fade"] if s.get("fade") is not None else s["planned"] + 3 for s in use)
    m = len(vals) // 2
    mid = vals[m] if len(vals) % 2 else (vals[m - 1] + vals[m]) / 2
    faded = sum(1 for s in use if s.get("fade") is not None)
    return {"minutes": int(min(max(round(mid), MIN_MIN), MAX_MIN)), "why": "fade" if 2 * faded >= len(use) else "longer",
            "from": len(use)}


# ---------------------------------------------------------------- high score
TRIES = 3
FIRST = ("grid_speed", "six_shot", "track_long")


def push(runs: list[dict], n: int = 3) -> dict:
    """Go for the high score: n scenarios, three full rounds each, normal size and speed, against your best. Picked by
    how close you are: your best of the last five against your record, plus how far your level went up since."""
    known = [x for x in tr.summary(runs) if x["best"] and x["runs"] >= 3]
    cand = []
    for x in known:
        mine = [r for r in runs if r["s"] == x["id"]]
        lately = [r["score"] for r in mine if not r.get("k")][-5:]
        ad = [r for r in mine if r.get("k")]
        up = (level(ad[-1]["k"]) - 100) / 100 if ad else 0
        cand.append((max(lately) / x["best"] + up, x))
    cand.sort(key=lambda c: -c[0])
    picked, groups = [], set()
    for _, x in cand:
        if x["group"] not in groups:
            picked.append((x["id"], x["best"]))
            groups.add(x["group"])
        if len(picked) == n:
            break
    for s in FIRST:
        if len(picked) >= n:
            break
        if s not in {p[0] for p in picked}:
            picked.append((s, next((x["best"] for x in tr.summary(runs) if x["id"] == s), None)))
    items = [{"id": s, "name": tr.SCENARIOS[s]["name"], "seconds": tr.SCENARIOS[s]["seconds"], "why": "high score", "best": b, "try": i + 1}
             for s, b in picked for i in range(TRIES)]
    return {"kind": "push", "name": "High score", "minutes": math.ceil(sum(i["seconds"] + PAUSE_S for i in items) / 60),
            "items": items, "tries": TRIES}
