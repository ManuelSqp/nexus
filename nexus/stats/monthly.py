"""4.95: the practice streak and the monthly report of one player.

practice_days(): every day the player practised, worked out from what they actually did (aim trainer rounds, drills
on the 3D maps, the sound trainer, the callouts quiz) plus the days ticked by hand under Training. streak(): how many
days in a row up to today (or yesterday, if today isn't done yet), the best run, the last 28 days.

report(): one month against the month before: how much was practised; the matches (win rate, ACS, K/D, headshot %,
ADR, first kills against first deaths); the aim trainer's scenarios and the drills on the maps that got better or
worse (the median of the month against the median of the month before, at least 3 rounds or sessions on each side)."""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

MIN_N = 3                       # a scenario or drill needs this many runs in both months to be compared
KINDS = {"trainer": "Aim trainer", "drills": "Drills on the maps", "daily": "Daily range challenge", "sound": "Sound",
         "callouts": "Callouts", "ticked": "Ticked"}
DAILY_ID = "r-" + __import__("hashlib").sha1(b"daily challenge").hexdigest()[:10]     # 5.50: stats/drills.py DAILY_ID


def _day(ts) -> str | None:
    try:
        return dt.date.fromtimestamp(float(ts)).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def practice_days(trainer: list[dict], drills: dict, sound: list[dict], callouts: list[dict],
                  ticked: list[str], kovaaks: list[dict] | None = None, deathmatch: list[str] | None = None) -> dict[str, set[str]]:
    """{ISO day: {what was practised}}. 5.79: also KovaaK's scores (from the app) and deathmatch games (your match
    list), so a warm-up done there counts without a tick."""
    out: dict[str, set[str]] = defaultdict(set)
    for r in kovaaks or []:
        d = r.get("d") or _day(r.get("t"))
        if d:
            out[d].add("kovaaks")
    for d in deathmatch or []:
        out[str(d)].add("deathmatch")
    for r in trainer or []:
        d = r.get("d") or _day(r.get("t"))
        if d:
            out[d].add("trainer")
    for did, runs in (drills or {}).items():
        for r in runs or []:
            d = _day(r.get("at"))
            if d:
                out[d].add("drills")
                if did == DAILY_ID:                  # 5.50: the daily range challenge counts on its own too
                    out[d].add("daily")
    for r in sound or []:
        if r.get("d"):
            out[r["d"]].add("sound")
    for r in callouts or []:
        d = r.get("d") or _day(r.get("t"))
        if d:
            out[d].add("callouts")
    for d in ticked or []:
        out[str(d)].add("ticked")
    return dict(out)


def streak(days: dict, today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    have = set(days)
    d = today if today.isoformat() in have else today - dt.timedelta(days=1)
    now = 0
    while d.isoformat() in have:
        now += 1
        d -= dt.timedelta(days=1)
    best, run, prev = 0, 0, None
    for x in sorted(have):
        try:
            cur = dt.date.fromisoformat(x)
        except ValueError:
            continue
        run = run + 1 if prev is not None and (cur - prev).days == 1 else 1
        best = max(best, run)
        prev = cur
    last = [{"day": (today - dt.timedelta(days=i)).isoformat(), "what": sorted(days.get((today - dt.timedelta(days=i)).isoformat(), []))}
            for i in range(27, -1, -1)]
    return {"now": now, "best": best, "today": today.isoformat() in have, "last28": last, "total": len(have)}


def month_of(s: str | None, today: dt.date | None = None) -> dt.date:
    today = today or dt.date.today()
    try:
        y, m = (int(x) for x in str(s or "").split("-"))
        return dt.date(y, m, 1)
    except ValueError:
        return today.replace(day=1)


def prev_month(m: dt.date) -> dt.date:
    return (m - dt.timedelta(days=1)).replace(day=1)


def next_month(m: dt.date) -> dt.date:
    return (m + dt.timedelta(days=32)).replace(day=1)


def _in(day: str, m: dt.date) -> bool:
    return day[:7] == m.isoformat()[:7]


def _median(v: list) -> float | None:
    v = sorted(x for x in v if isinstance(x, (int, float)))
    if not v:
        return None
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def match_numbers(rows: list[dict]) -> dict:
    n = len(rows)
    if not n:
        return {"games": 0}
    rounds = sum(r.get("rounds") or 0 for r in rows) or 1
    k = sum(r.get("kills") or 0 for r in rows)
    d = sum(r.get("deaths") or 0 for r in rows)
    shots = [sum((r.get("shots") or [0, 0, 0])[i] for r in rows) for i in range(3)]
    return {"games": n, "win": round(100 * sum(r.get("won") or 0 for r in rows) / n),
            "acs": round(sum((r.get("acs") or 0) * (r.get("rounds") or 0) for r in rows) / rounds, 1),
            "kd": round(k / d, 2) if d else None,
            "hs": round(100 * shots[0] / sum(shots), 1) if sum(shots) else None,
            "adr": round(sum((r.get("adr") or 0) * (r.get("rounds") or 0) for r in rows) / rounds, 1),
            "fk": sum(r.get("fk") or 0 for r in rows), "fd": sum(r.get("fd") or 0 for r in rows)}


MATCH_ROWS = [("win", "Win rate", "%", True), ("acs", "ACS", "", True), ("kd", "K/D", "", True),
              ("hs", "Headshots", "%", True), ("adr", "ADR", "", True)]


def _compare(now, before, up: bool, eps: float) -> str:
    if now is None or before is None:
        return ""
    if abs(now - before) < eps:
        return "same"
    return "better" if (now > before) == up else "worse"


def report(month: dt.date, rows: list[dict], trainer: list[dict], drills: dict, days: dict,
           names: dict | None = None, drill_names: dict | None = None, higher: set | None = None,
           today: dt.date | None = None) -> dict:
    """month: its first day. rows: the player's games (started_at ISO). trainer: the aim trainer's runs ({s, score,
    d}); drills: {drill id: [runs {at, kind, reps, map, where}]}; days: practice_days(). names: scenario id -> name;
    drill_names: kind -> name; higher: drill kinds where bigger is better."""
    names, drill_names, higher = names or {}, drill_names or {}, higher or set()
    pm = prev_month(month)
    today = today or dt.date.today()
    # practice
    def dcount(m):
        return sum(1 for d in days if _in(d, m))
    by_kind = defaultdict(int)
    for d, what in days.items():
        if _in(d, month):
            for w in what:
                by_kind[w] += 1
    last_day = min(today, next_month(month) - dt.timedelta(days=1))
    cal = []
    d = month
    while d < next_month(month):
        cal.append({"day": d.isoformat(), "n": d.day, "what": sorted(days.get(d.isoformat(), [])), "future": d > today,
                    "wd": d.weekday()})
        d += dt.timedelta(days=1)
    practice = {"days": dcount(month), "before": dcount(pm), "of": max(1, (last_day - month).days + 1) if month <= today else 0,
                "kinds": [{"k": k, "name": KINDS[k], "days": by_kind[k]} for k in KINDS if by_kind.get(k)], "cal": cal}
    # matches
    cur = [r for r in rows if _in((r.get("started_at") or "")[:10], month)]
    old = [r for r in rows if _in((r.get("started_at") or "")[:10], pm)]
    mn, mb = match_numbers(cur), match_numbers(old)
    match_rows = []
    for key, label, unit, up in MATCH_ROWS:
        a, b = mn.get(key), mb.get(key)
        match_rows.append({"key": key, "label": label, "unit": unit, "now": a, "before": b,
                           "trend": _compare(a, b, up, 0.05 if key == "kd" else 1 if unit == "%" else 3)})
    if mn.get("games"):
        match_rows.append({"key": "open", "label": "First kills – first deaths", "unit": "", "now": mn["fk"] - mn["fd"],
                           "before": mb["fk"] - mb["fd"] if mb.get("games") else None,
                           "trend": _compare(mn["fk"] - mn["fd"], mb["fk"] - mb["fd"], True, 1) if mb.get("games") else ""})
    # the aim trainer
    sc = defaultdict(lambda: [[], []])
    for r in trainer or []:
        d = r.get("d") or ""
        if r.get("k"):                       # rounds made harder or easier don't count
            continue
        if _in(d, month):
            sc[r.get("s")][0].append(r.get("score"))
        elif _in(d, pm):
            sc[r.get("s")][1].append(r.get("score"))
    aim = []
    for sid, (a, b) in sc.items():
        if len(a) >= MIN_N and len(b) >= MIN_N:
            ma, mb2 = _median(a), _median(b)
            if mb2:
                aim.append({"id": sid, "name": names.get(sid, sid), "now": round(ma), "before": round(mb2),
                            "pct": round(100 * (ma - mb2) / mb2), "n": len(a)})
    aim.sort(key=lambda x: -x["pct"])
    # drills on the maps: per kind, the reps' median
    dk = defaultdict(lambda: [[], []])
    for runs in (drills or {}).values():
        for r in runs or []:
            day = _day(r.get("at")) or ""
            vals = [x for x in r.get("reps") or [] if isinstance(x, (int, float))]
            if not vals:
                continue
            if _in(day, month):
                dk[r.get("kind") or "death"][0].append(_median(vals))
            elif _in(day, pm):
                dk[r.get("kind") or "death"][1].append(_median(vals))
    dr = []
    for kind, (a, b) in dk.items():
        if len(a) >= MIN_N and len(b) >= MIN_N:
            ma, mb2 = _median(a), _median(b)
            up = kind in higher
            dr.append({"kind": kind, "name": drill_names.get(kind, kind), "now": round(ma, 2), "before": round(mb2, 2),
                       "sessions": len(a), "trend": _compare(ma, mb2, up, 0.5 if up else 0.03), "up": up})
    better = [x["name"] for x in aim if x["pct"] >= 3][:3] + [x["name"] for x in dr if x["trend"] == "better"]
    worse = [x["name"] for x in aim if x["pct"] <= -3][-3:] + [x["name"] for x in dr if x["trend"] == "worse"]
    better += [x["label"] for x in match_rows if x["trend"] == "better"]
    worse += [x["label"] for x in match_rows if x["trend"] == "worse"]
    # 5.50: the daily range challenge this month: days played and the best session
    dl = [r for r in (drills or {}).get(DAILY_ID, []) if _in(_day(r.get("at")) or "", month)]
    daily = None
    if dl:
        best = max(dl, key=lambda r: ((r.get("detail") or {}).get("kills", 0), -(r.get("detail") or {}).get("deaths", 0)))
        daily = {"days": len({_day(r.get("at")) for r in dl}), "best": int((best.get("detail") or {}).get("kills", 0)),
                 "deaths": int((best.get("detail") or {}).get("deaths", 0))}
    return {"month": month.isoformat()[:7], "label": month.strftime("%B %Y"), "prev": pm.isoformat()[:7], "daily": daily,
            "next": next_month(month).isoformat()[:7] if next_month(month) <= today.replace(day=1) else "",
            "before_label": pm.strftime("%B"), "practice": practice, "matches": {"now": mn, "before": mb, "rows": match_rows},
            "aim": {"up": [x for x in aim if x["pct"] > 0][:5], "down": [x for x in aim if x["pct"] < 0][-5:][::-1]},
            "drills": dr, "better": better, "worse": worse}
