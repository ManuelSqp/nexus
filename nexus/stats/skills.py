"""Skills in one match, graded against players of your rank (the report's skill radar).

Your numbers come from the match itself (games.row_from_match). The yardstick is everyone else in the lobbies of
your own stored matches (games.peer_metrics: rank, ACS, kills/deaths/assists per round, ADR, HS share, KAST share,
first kills, first deaths, 0-100 score) whose rank is within one division of yours in this match. Every metric
gets a percentile ("better than 62 % of them") and a letter from GRADES; a metric with fewer than MIN_PEERS such
player-games gets its value but no grade. A skill is the mean percentile of its graded metrics; the overall is the
mean of the skills. Your own numbers without a lobby yardstick (trades) show as values only.

Aim and Movement come from replay files (replayskills.py: pre-aim angle, facing at the fight, still when fighting),
graded against players of your rank in your other measured replays; without a replay they stay ungraded."""
from __future__ import annotations

from collections import Counter

from .rank import tier_id, tier_name

GRADES = ((90, "S"), (70, "A"), (40, "B"), (15, "C"), (0, "D"))      # percentile from -> letter
MIN_PEERS = 30
SAME = 1                                                              # divisions either side count as your rank

# metric: label, how to read it from a peer entry and its match rounds, higher is better, format
METRICS = {
    "acs": ("ACS", lambda p, n: p[1], True, "{:.0f}"),
    "adr": ("ADR", lambda p, n: p[5], True, "{:.0f}"),
    "kpr": ("Kills / round", lambda p, n: p[2], True, "{:.2f}"),
    "dpr": ("Deaths / round", lambda p, n: p[3], False, "{:.2f}"),
    "apr": ("Assists / round", lambda p, n: p[4], True, "{:.2f}"),
    "hs": ("Headshot %", lambda p, n: None if p[6] is None else 100 * p[6], True, "{:.1f} %"),
    "kast": ("KAST", lambda p, n: 100 * p[7], True, "{:.0f} %"),
    "fkr": ("First kills / round", lambda p, n: p[8] / n, True, "{:.2f}"),
    "fdr": ("First deaths / round", lambda p, n: p[9] / n, False, "{:.2f}"),
    "score": ("Points per round", lambda p, n: p[10] if len(p) > 10 else None, True, "{:.0f}"),
}
# from the replay file (replayskills.py): label, higher is better, format
REPLAY = {
    "preaim": ("Pre-aim angle", False, "{:.1f}°"),
    "facing": ("Facing the enemy at the fight", True, "{:.0f} %"),
    "still": ("Still when fighting", True, "{:.0f} %"),
}
SKILLS = (  # name, what it is, metrics: OP.GG's axes where Nexus can measure them, and its own
    ("Aim", "Your view on the enemy before the fight", ("preaim", "facing")),
    ("Precision", "Where bullets land", ("hs",)),
    ("Movement", "Still when the fight happens", ("still",)),
    ("Impact", "Win the fights", ("acs", "adr", "kpr")),
    ("Entry", "Take the first duel", ("fkr", "fdr")),
    ("Teamplay", "Fight with the team", ("apr",)),
    ("Game sense", "Stay alive, stay useful", ("dpr", "kast")),
    ("Round swing", "Rounds you turned (the power graph)", ("score",)),
)
RANKED = ("competitive", "premier")


def grade(pct: float | None) -> str | None:
    return None if pct is None else next(g for lim, g in GRADES if pct >= lim)


def percentile(v: float, xs: list[float], higher: bool) -> float:
    """Share of xs you beat (ties count half), in %."""
    below = sum(x < v for x in xs) if higher else sum(x > v for x in xs)
    return 100 * (below + 0.5 * sum(x == v for x in xs)) / len(xs)


def own(row: dict, points: int | None, replay: dict | None = None) -> dict:
    """Your numbers of this match in the peers' shape (games.row_from_match row), plus the replay's (or None)."""
    n = row["rounds"] or 1
    shots = sum(row.get("shots") or [])
    return {"acs": row["acs"], "adr": row["adr"], "kpr": row["kills"] / n, "dpr": row["deaths"] / n,
            "apr": row["assists"] / n, "hs": 100 * row["shots"][0] / shots if shots else None,
            "kast": 100 * row["kast"] / n, "fkr": row["fk"] / n, "fdr": row["fd"] / n, "score": points,
            **{k: (replay or {}).get(k) for k in REPLAY}}


def _pool(row: dict, me: int, rows: list[dict]) -> list[tuple[list, int]]:
    """Everyone of your rank (SAME divisions either way) in the lobbies of your other full matches."""
    return [(p, r["rounds"] or 1) for r in rows if r.get("source") == "full" and r.get("match_id") != row["match_id"]
            for p in r.get("peers") or [] if abs(p[0] - me) <= SAME]


def _graded(you: dict, pool: list, rpool: list) -> dict:
    """Per metric: your value, its percentile among the pool (replay metrics: rpool) and the grade (None with fewer
    than MIN_PEERS)."""
    out = {}
    for key, (_, higher, _) in REPLAY.items():
        v, xs = you[key], [d[key] for d in rpool if d.get(key) is not None]
        pct = percentile(v, xs, higher) if v is not None and len(xs) >= MIN_PEERS else None
        out[key] = {"v": v, "pct": pct, "n": len(xs)}
    for key, (label, read, higher, fmt) in METRICS.items():
        v = you[key]
        xs = [x for x in (read(p, n) for p, n in pool) if x is not None]
        pct = percentile(v, xs, higher) if v is not None and len(xs) >= MIN_PEERS else None
        out[key] = {"v": v, "pct": pct, "n": len(xs)}
    return out


def _skills(metrics: dict) -> tuple[list[dict], int | None]:
    """Metrics -> the skills (mean percentile of their graded metrics) and the overall (mean of the skills)."""
    for key, m in metrics.items():
        label, fmt = (METRICS[key][0], METRICS[key][3]) if key in METRICS else (REPLAY[key][0], REPLAY[key][2])
        m.update(label=label, value=None if m["v"] is None else fmt.format(m["v"]),
                 pct=None if m["pct"] is None else round(m["pct"]), grade=grade(m["pct"]))
    skills = []
    for name, what, keys in SKILLS:
        ps = [metrics[k]["pct"] for k in keys if metrics[k]["pct"] is not None]
        pct = round(sum(ps) / len(ps)) if ps else None
        skills.append({"name": name, "what": what, "pct": pct, "grade": grade(pct), "metrics": [metrics[k] for k in keys]})
    graded = [s["pct"] for s in skills if s["pct"] is not None]
    return skills, round(sum(graded) / len(graded)) if graded else None


def _rpool(rpool: list[dict], me: int, match_id: str) -> list[dict]:
    """Players of your rank in the other measured replays (replayskills.pool entries)."""
    return [d for d in rpool if d.get("match") != match_id and abs(d["tier"] - me) <= SAME]


def build(row: dict | None, points: int | None, tier: str, rows: list[dict], replay: dict | None = None,
          rpool: list[dict] = ()) -> dict | None:
    """The report's skills: row is this match's game row for you, rows your stored games (newest first), replay your
    numbers from this match's replay (replayskills), rpool every measured replay's players."""
    me = tier_id(tier)
    if row is None or me is None:
        return None
    pool = _pool(row, me, rows)
    skills, overall = _skills(_graded(own(row, points, replay), pool, _rpool(list(rpool), me, row["match_id"])))
    traded = f"{row['traded_deaths']} of {row['deaths']}" if row.get("deaths") else None
    return {"rank": tier_name(me), "peers": len(pool), "overall": overall, "grade": grade(overall), "skills": skills,
            "extra": [x for x in (("Deaths traded", traded), ("Trade kills", str(row.get("trade_kills", 0)))) if x[1]]}


def profile(rows: list[dict], n: int = 20, replays=None, rpool: list[dict] = ()) -> dict | None:
    """Home's power graph: your last n ranked full games, each graded against players of your rank in that game,
    then averaged per metric (a metric graded in fewer than half of the games that have it stays ungraded).
    replays(match_id) -> your replay numbers of that game or None."""
    from .power import points
    games = [r for r in rows if r.get("source") == "full" and r.get("queue") in RANKED and r.get("peers")
             and tier_id(r.get("tier")) is not None][:n]
    per = [_graded(own(r, points((r.get("power") or {}).get("score")), replays(r["match_id"]) if replays else None),
                   _pool(r, tier_id(r["tier"]), rows), _rpool(list(rpool), tier_id(r["tier"]), r["match_id"]))
           for r in games]
    if not per:
        return None
    metrics = {}
    for key in (*METRICS, *REPLAY):
        vs = [m[key]["v"] for m in per if m[key]["v"] is not None]
        ps = [m[key]["pct"] for m in per if m[key]["pct"] is not None]
        metrics[key] = {"v": sum(vs) / len(vs) if vs else None, "n": len(ps),
                        "pct": sum(ps) / len(ps) if ps and len(ps) * 2 >= len(vs) else None}
    skills, overall = _skills(metrics)
    if overall is None:                       # nobody of your rank to grade against yet: no empty radar
        return None
    rank = Counter(tier_name(tier_id(r["tier"])) for r in games).most_common(1)[0][0]
    return {"rank": rank, "games": len(per), "overall": overall, "grade": grade(overall), "skills": skills, "extra": []}


def radar(skills: list[dict], r: float = 110, c: float = 150) -> dict:
    """SVG points for the radar: the rings, the axes with their label spots, and your shape through the graded
    skills (an ungraded one is left out, never drawn as 0)."""
    import math
    n = len(skills)
    ang = [math.pi * (-0.5 + 2 * i / n) for i in range(n)]

    def at(k, f):
        return round(c + f * r * math.cos(ang[k]), 1), round(c + f * r * math.sin(ang[k]), 1)
    rings = [" ".join("%s,%s" % at(k, f) for k in range(n)) for f in (0.25, 0.5, 0.75, 1.0)]
    shape = [at(k, s["pct"] / 100) for k, s in enumerate(skills) if s["pct"] is not None]   # ungraded: no corner
    return {"rings": rings, "axes": [at(k, 1.0) for k in range(n)], "labels": [at(k, 1.22) for k in range(n)],
            "shape": " ".join("%s,%s" % p for p in shape), "dots": shape, "c": c}
