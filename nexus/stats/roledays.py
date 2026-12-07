"""5.49: Roles day by day (Team › Roles › Day by day).

The Roles tab gives each player a 0-100 fit per team role over all his games. This looks at it day by day:

- **each day the team played**: per player the agents (and their agent role), the team role he *played like* that
  day (the best of the same fit scores, read from that day's games only), his numbers that day against his own
  usual (ACS, K/D, KAST, first kills and deaths, wins), the one or two things he did clearly differently from usual,
  and the team's comms and mood from the post-match check-ins;
- **over the days**: per player, how he does on the days he plays like each role; when he's clearly better in a
  role other than his own (more KAST without losing more, or winning clearly more), it says so;
- **role switches**: two players whose roles fit better the other way round (by the fit over all games), with
  what the numbers rest on;
- **fit over time**: each role's fit from the last FIT_WINDOW games against the FIT_WINDOW games before 30 days ago.

Everything comes from the stored games (rows of stats/games.py); nothing calls a model.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from . import roles as agent_roles
from .teamroles import PRIMARY, metrics, scores

DAYS_SHOWN = 14
FIT_WINDOW = 10          # games with round data for "fit now" and "fit 30 days ago"
VERDICT_MIN_DAYS = 3     # days in each of two roles before comparing them
SWAP_MIN_GAIN = 15       # fit points two players gain together by swapping roles
LIKE_MIN = 35            # a day's best role below this: no clear role that day
FIT_MOVED = 15           # 5.51: a role fit that moved this much in a week goes into the weekly team report

# (metric, more, less, the difference that counts, kind)
TENDENCIES = [
    ("first_in_att", "first into the fight on attack more than usual", "less often first in on attack than usual", 0.10, "pct"),
    ("iso_att", "fought far from the team more than usual", "stayed closer to the team than usual", 0.12, "pct"),
    ("trade_share", "traded his teammates more than usual", "fewer trade kills than usual", 0.08, "pct"),
    ("def_survive", "survived more defense rounds than usual", "died more on defense than usual", 0.15, "pct"),
    ("apr", "more assists than usual", "fewer assists than usual", 0.10, "num"),
    ("op_share", "played the Operator more than usual", "played the Operator less than usual", 0.15, "pct"),
]


def day_of(r: dict) -> date | None:
    """The local day a game started on."""
    try:
        return datetime.fromisoformat(str(r.get("started_at") or "").replace("Z", "+00:00")).astimezone().date()
    except ValueError:
        return None


def perf(rows: list[dict]) -> dict:
    """{games, wins, win (0-1), acs, kd, kast (0-1, games with round data only), fk, fd}."""
    n = len(rows)
    if not n:
        return {"games": 0}
    full = [r for r in rows if r.get("source") == "full"]
    rounds = sum(r.get("rounds") or 0 for r in full)
    deaths = sum(r.get("deaths") or 0 for r in rows)
    wins = sum(r.get("won") or 0 for r in rows)
    return {"games": n, "wins": wins, "win": wins / n, "acs": sum(r.get("acs") or 0 for r in rows) / n,
            "kd": sum(r.get("kills") or 0 for r in rows) / max(1, deaths),
            "kast": sum(r.get("kast") or 0 for r in full) / rounds if rounds else None,
            "fk": sum(r.get("fk") or 0 for r in full), "fd": sum(r.get("fd") or 0 for r in full)}


def played_like(rows: list[dict]) -> dict | None:
    """The team role a set of games looks most like: {"role", "score", "evidence", "op"} or None (no round data,
    or nothing clear)."""
    sc = scores(metrics(rows), min_games=1)
    if not sc:
        return None
    best = max(PRIMARY, key=lambda r: sc[r]["score"])
    if sc[best]["score"] < LIKE_MIN:
        return None
    return {"role": best, "score": sc[best]["score"], "evidence": sc[best]["evidence"],
            "op": sc["Operator"]["score"] >= 60}


def tendencies(day: dict, usual: dict, top: int = 2) -> list[str]:
    """What a player did clearly differently from his usual on a day (from teamroles.metrics of both)."""
    out = []
    for key, more, less, gap, kind in TENDENCIES:
        a, b = day.get(key), usual.get(key)
        if a is None or b is None or abs(a - b) < gap:
            continue
        f = (lambda v: f"{v:.0%}") if kind == "pct" else (lambda v: f"{v:.2f}")
        out.append((abs(a - b) / gap, f"{more if a > b else less} ({f(a)}, usually {f(b)})"))
    return [t for _k, t in sorted(out, key=lambda x: -x[0])[:top]]


def _assigned_primary(m: dict) -> str | None:
    return next((r for r in m.get("assigned") or [] if r in PRIMARY), None)


def days(members: list[dict], checkins: dict | None = None, names: dict[int, str] | None = None,
         limit: int = DAYS_SHOWN) -> list[dict]:
    """members: [{label, pid, kind, rows, assigned}] -> the last `limit` days anyone played, newest first:
    [{day, together: {games, wins, losses}, mood, comms, caller, players: [...]}]."""
    by_day: dict[date, dict[int, list[dict]]] = defaultdict(lambda: defaultdict(list))
    usual = {}
    for m in members:
        usual[m["pid"]] = (metrics(m["rows"]), perf(m["rows"]))
        for r in m["rows"]:
            d = day_of(r)
            if d is not None:
                by_day[d][m["pid"]].append(r)
    out = []
    for d in sorted(by_day, reverse=True)[:limit]:
        per = by_day[d]
        mids = Counter(r["match_id"] for rows in per.values() for r in rows if r.get("match_id"))
        shared = {mid for mid, n in mids.items() if n >= 2}
        won = {}
        for rows in per.values():
            for r in rows:
                if r.get("match_id") in shared:
                    won[r["match_id"]] = r.get("won")
        players = []
        for m in members:
            rows = per.get(m["pid"])
            if not rows:
                continue
            um, up = usual[m["pid"]]
            pf = perf(rows)
            agents = Counter(r["agent"] for r in rows)
            players.append({
                "label": m["label"], "pid": m["pid"], "kind": m["kind"], "assigned": _assigned_primary(m),
                "agents": [{"agent": a, "role": agent_roles.role_of(a), "n": n} for a, n in agents.most_common()],
                "like": played_like(rows), "perf": pf, "usual": up,
                "together": sum(1 for r in rows if r.get("match_id") in shared),
                "tendencies": tendencies(metrics(rows), um)})
        cs = [checkins[mid] for mid in shared if checkins and mid in checkins and checkins[mid]]
        comms = [a["comms"] for c in cs for a in c.values() if a.get("comms")]
        mood = [a["mood"] for c in cs for a in c.values() if a.get("mood")]
        votes = Counter(a["caller"] for c in cs for a in c.values() if a.get("caller"))
        caller = votes.most_common(1)[0][0] if votes else None
        out.append({"day": d, "players": players,
                    "together": {"games": len(shared), "wins": sum(1 for v in won.values() if v == 1),
                                 "losses": sum(1 for v in won.values() if v == 0)},
                    "comms": sum(comms) / len(comms) if comms else None,
                    "mood": sum(mood) / len(mood) if mood else None,
                    "caller": (names or {}).get(int(caller)) if caller else None})
    return out


def by_role(m: dict) -> dict:
    """One player over all his days: {"roles": {role: {days, games, win, kast, acs}}, "main", "verdict"}.
    The verdict names a role he does clearly better in than his main one (both with VERDICT_MIN_DAYS days)."""
    per_day: dict[date, list[dict]] = defaultdict(list)
    for r in m["rows"]:
        d = day_of(r)
        if d is not None:
            per_day[d].append(r)
    groups: dict[str, list[dict]] = defaultdict(list)
    count: Counter = Counter()
    for rows in per_day.values():
        lk = played_like(rows)
        if lk:
            groups[lk["role"]].extend(rows)
            count[lk["role"]] += 1
    stats = {role: {"days": count[role], **perf(rows)} for role, rows in groups.items()}
    main = _assigned_primary(m) or (count.most_common(1)[0][0] if count else None)
    verdict = None
    a = stats.get(main)
    if a and a["days"] >= VERDICT_MIN_DAYS and a.get("kast") is not None:
        best = None
        for role, b in stats.items():
            if role == main or b["days"] < VERDICT_MIN_DAYS or b.get("kast") is None:
                continue
            dk, dw = b["kast"] - a["kast"], b["win"] - a["win"]
            if (dk >= 0.05 and dw >= -0.10) or (dw >= 0.15 and dk >= -0.03 and min(a["days"], b["days"]) >= 5):
                if best is None or dk + dw > best[1]:
                    best = (role, dk + dw, b)
        if best:
            verdict = {"role": best[0], "from": main, "better": best[2], "now": a}
    return {"roles": dict(sorted(stats.items(), key=lambda kv: -kv[1]["days"])), "main": main, "verdict": verdict}


def swaps(players: list[dict]) -> list[dict]:
    """players: [{label, scores (teamroles.scores over all games), role (his role now)}] -> role switches between two
    players that fit better by SWAP_MIN_GAIN or more together, best first (at most 3, nobody twice)."""
    have = [p for p in players if p.get("scores") and p.get("role") in PRIMARY]
    cands = []
    for i, a in enumerate(have):
        for b in have[i + 1:]:
            ra, rb = a["role"], b["role"]
            if ra == rb:
                continue
            sa, sb = a["scores"], b["scores"]
            gain = sa[rb]["score"] + sb[ra]["score"] - sa[ra]["score"] - sb[rb]["score"]
            if gain >= SWAP_MIN_GAIN:
                cands.append({"a": a["label"], "b": b["label"], "a_to": rb, "b_to": ra, "gain": gain,
                              "a_fit": (sa[ra]["score"], sa[rb]["score"]), "b_fit": (sb[rb]["score"], sb[ra]["score"]),
                              "why": [(a["label"], sa[rb]["evidence"][:2]), (b["label"], sb[ra]["evidence"][:2])]})
    out, used = [], set()
    for c in sorted(cands, key=lambda c: -c["gain"]):
        if c["a"] in used or c["b"] in used:
            continue
        used |= {c["a"], c["b"]}
        out.append(c)
        if len(out) == 3:
            break
    return out


def fit_trend(rows: list[dict], today: date | None = None, ago: int = 30) -> dict | None:
    """{role: (fit now, fit `ago` days ago)} from the last FIT_WINDOW games with round data before each point."""
    today = today or date.today()
    full = sorted((r for r in rows if r.get("source") == "full" and r.get("v", 1) >= 2 and day_of(r)),
                  key=lambda r: str(r.get("started_at")))
    now = full[-FIT_WINDOW:]
    then = [r for r in full if day_of(r) <= today - timedelta(days=ago)][-FIT_WINDOW:]
    if len(now) < FIT_WINDOW // 2 or len(then) < FIT_WINDOW // 2:
        return None
    a, b = scores(metrics(now), min_games=1), scores(metrics(then), min_games=1)
    return {r: (a[r]["score"], b[r]["score"]) for r in PRIMARY + ["Operator"]}


# ---------------------------------------------------------------- 5.66: roles over the season
SEASON_WEEKS = 12


def season(members: list[dict], today: date | None = None, weeks: int = SEASON_WEEKS) -> dict:
    """Per player and week (the last `weeks`, oldest first): the role he played like that week, his games and wins.
    {"weeks": [Monday ISO], "rows": [{label, kind, assigned, cells: [{role, games, wins} | None]}]}"""
    today = today or date.today()
    monday = today - timedelta(days=today.weekday())
    starts = [monday - timedelta(weeks=w) for w in range(weeks - 1, -1, -1)]
    rows = []
    for m in members:
        by_week: dict[date, list[dict]] = defaultdict(list)
        for r in m["rows"]:
            d = day_of(r)
            if d is not None and d >= starts[0]:
                by_week[d - timedelta(days=d.weekday())].append(r)
        cells = []
        for s in starts:
            rs = by_week.get(s) or []
            if not rs:
                cells.append(None)
                continue
            like = played_like(rs)
            cells.append({"role": like["role"] if like else "", "games": len(rs), "wins": sum(1 for r in rs if r.get("won"))})
        if any(cells):
            rows.append({"label": m["label"], "kind": m.get("kind"), "assigned": _assigned_primary(m), "cells": cells})
    return {"weeks": [s.isoformat() for s in starts], "rows": rows}
