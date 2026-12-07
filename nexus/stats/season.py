"""4.97: the Premier stage in numbers: the points over the stage and the season review at its end.

points(): Riot's points rule for a stage week by week (as Nexus knows it): a win 100, a loss 25, two counted matches a
week (the first two you play); the cumulative line over the reviewed Premier matches of the stage, plus the real
numbers Nexus saw on the way (snapshots, one a day, from the Premier sync), and the playoff line.
review(): the stage at a glance: record, points, place, per map, against whom, the strats that worked, what kept
coming back in the review evenings."""
from __future__ import annotations

from collections import defaultdict

WIN, LOSS, COUNTED = 100, 25, 2
KEEP_SNAPSHOTS = 120


def snapshot(hist: list | None, points, day: str) -> list:
    """The real points of the day (one per day, the last one wins). -> the new list (unchanged if points is None)."""
    hist = [x for x in (hist or []) if isinstance(x, list) and len(x) == 2]
    if points is None:
        return hist
    try:
        pts = int(points)
    except (TypeError, ValueError):
        return hist
    hist = [x for x in hist if x[0] != day] + [[day, pts]]
    return sorted(hist)[-KEEP_SNAPSHOTS:]


def stage_matches(reviews: list[dict], sched: dict | None) -> list[dict]:
    """The Premier matches (no tournaments) inside the stage's weeks, oldest first, each with its week."""
    weeks = (sched or {}).get("weeks") or []
    out = []
    for r in reviews or []:
        if r.get("tournament"):
            continue
        day = (r.get("started_at") or "")[:10]
        w = next((w for w in weeks if w["starts"] <= day <= w["ends"]), None)
        if w:
            out.append({**r, "week": w["week"], "day": day})
    return sorted(out, key=lambda r: r.get("started_at") or "")


def points(reviews: list[dict], sched: dict | None, snapshots: list | None = None, need: int = 600) -> dict:
    ms = stage_matches(reviews, sched)
    per_week: dict = defaultdict(int)
    total, line = 0, []
    for r in ms:
        counted = per_week[r["week"]] < COUNTED
        per_week[r["week"]] += 1
        delta = (WIN if r.get("won") else LOSS) if counted else 0
        total += delta
        line.append({"day": r["day"], "week": r["week"], "map": r.get("map"), "won": bool(r.get("won")), "score": r.get("score"),
                     "opponent": r.get("opponent"), "delta": delta, "counted": counted, "total": total})
    return {"matches": line, "total": total, "snapshots": [x for x in (snapshots or [])], "need": need,
            "weeks": [{"week": w["week"], "map": w.get("map"), "starts": w["starts"]} for w in (sched or {}).get("weeks") or []]}


def pace(p: dict, target: int | None, today: str) -> dict | None:
    """5.54: the stage's points target: the weeks left (schedule), the points a week so far (two counted matches),
    where that ends, and what a week it takes. today: ISO day."""
    if not target or not p.get("weeks"):
        return None
    played = sorted({m["week"] for m in p["matches"]})
    cur = [w for w in p["weeks"] if w["starts"] <= today]
    in_cur = sum(1 for m in p["matches"] if cur and m["week"] == cur[-1]["week"] and m["counted"])
    left = sum(1 for w in p["weeks"] if w["starts"] > today) + (1 if cur and in_cur < COUNTED else 0)
    per_week = round(p["total"] / len(played)) if played else None
    projected = p["total"] + (per_week or 0) * left
    need = max(0, target - p["total"])
    return {"target": target, "total": p["total"], "weeks_left": left, "per_week": per_week, "projected": projected,
            "need_per_week": round(need / left) if left else None, "on_pace": projected >= target, "reached": p["total"] >= target,
            "possible": need <= left * COUNTED * WIN}


def chart(p: dict, w: int = 640, h: int = 200, pad: int = 34, target: int | None = None) -> dict:
    """The line's points for an SVG: x by match (equal steps), y by points, the playoff line. -> {pts, need_y, ticks}"""
    xs = p["matches"]
    top = max([p["need"], target or 0] + [m["total"] for m in xs] + [s[1] for s in p["snapshots"]] + [100])
    top = (top // 100 + 1) * 100
    n = max(1, len(xs))
    X = lambda i: round(pad + (w - pad - 10) * (i + 1) / (n + 1), 1)          # noqa: E731
    Y = lambda v: round(h - pad + 10 - (h - pad) * v / top, 1)               # noqa: E731
    pts = [{"x": X(i), "y": Y(m["total"]), **m} for i, m in enumerate(xs)]
    return {"w": w, "h": h, "pts": [{"x": pad, "y": Y(0), "total": 0, "start": True}] + pts, "need_y": Y(p["need"]),
            "ticks": [{"v": v, "y": Y(v)} for v in range(0, top + 1, max(100, top // 4 // 100 * 100))], "x0": pad,
            "x1": w - 10, "base": Y(0), "target_y": Y(target) if target and target != p["need"] else None, "target": target}


def review(reviews: list[dict], sched: dict | None, placement: dict | None, strats: list[dict] | None = None,
           rates: dict | None = None, back: list[dict] | None = None) -> dict:
    """strats: [{id, name, map, side}]; rates: stratrates per strat id ({ran, won, pct}); back: [{text, in}] (what
    kept coming back in the review evenings)."""
    ms = stage_matches(reviews, sched)
    won = sum(1 for r in ms if r.get("won"))
    maps: dict[str, list] = defaultdict(lambda: [0, 0])
    for r in ms:
        maps[r.get("map") or "?"][0 if r.get("won") else 1] += 1
    by_map = sorted(({"map": m, "won": v[0], "lost": v[1], "pct": round(100 * v[0] / (v[0] + v[1]))} for m, v in maps.items()),
                    key=lambda x: (-x["pct"], -(x["won"] + x["lost"])))
    rates = rates or {}
    used = []
    for s in strats or []:
        r = rates.get(s["id"])
        if r and r.get("ran", 0) >= 3:
            used.append({"name": s["name"], "map": s["map"], "side": s["side"], "ran": r["ran"], "pct": r.get("pct", 0)})
    used.sort(key=lambda x: (-x["pct"], -x["ran"]))
    pl = placement or {}
    p = points(reviews, sched)
    return {"games": len(ms), "won": won, "lost": len(ms) - won, "points": pl.get("points", p["total"]),
            "estimated": p["total"], "place": pl.get("place"), "division": pl.get("division"),
            "conference": pl.get("conference"), "maps": by_map, "best_map": by_map[0] if by_map else None,
            "worst_map": by_map[-1] if len(by_map) > 1 else None, "strats_best": used[:3],
            "strats_worst": [x for x in used[::-1][:3] if x not in used[:3]], "back": back or [],
            "matches": ms[::-1]}


def players(members: list[tuple[str, list[dict]]], sched: dict | None) -> list[dict]:
    """5.59: each player's Premier games of the stage: [{name, games, won, acs, kd, agent}], the most games first."""
    weeks = (sched or {}).get("weeks") or []
    if not weeks:
        return []
    first = weeks[0]["starts"]
    last = max([w["ends"] for w in weeks] + [((sched.get("playoffs") or {}).get("ends") or "")])
    out = []
    for name, rows in members:
        rs = [r for r in rows if r.get("queue") == "premier" and first <= str(r.get("started_at") or "")[:10] <= last]
        if not rs:
            continue
        agents: dict[str, int] = defaultdict(int)
        for r in rs:
            agents[r.get("agent") or "?"] += 1
        deaths = sum(r.get("deaths", 0) for r in rs)
        out.append({"name": name, "games": len(rs), "won": sum(1 for r in rs if r.get("won")),
                    "acs": round(sum(r.get("acs", 0) for r in rs) / len(rs)),
                    "kd": round(sum(r.get("kills", 0) for r in rs) / deaths, 2) if deaths else None,
                    "agent": max(agents, key=lambda a: agents[a])})
    return sorted(out, key=lambda x: (-x["games"], -x["acs"]))


def discord_text(team: str, rv: dict, stage: str = "", players_: list[dict] | None = None) -> str:
    lines = [f"🏁 **{team}: the Premier stage{(' ' + stage) if stage else ''}**",
             f"{rv['won']}–{rv['lost']} in {rv['games']} matches · {rv['points']} points"
             + (f" · place {rv['place']} in division {rv['division']}" if rv.get("place") and rv.get("division") else "")]
    if rv["maps"]:
        lines.append("**Maps:** " + " · ".join(f"{m['map']} {m['won']}–{m['lost']}" for m in rv["maps"]))
    if rv["strats_best"]:
        lines.append("**Strats that worked:** " + ", ".join(f"{s['name']} ({s['pct']} % of {s['ran']})" for s in rv["strats_best"]))
    if rv["back"]:
        lines.append("**What kept coming back:** " + "; ".join(b["text"] for b in rv["back"][:3]))
    if players_:                                          # 5.59: the stage wrap-up
        lines.append("**Players:** " + " · ".join(
            f"{p['name']} {p['acs']} ACS" + (f", {p['kd']} K/D" if p["kd"] is not None else "") + f" ({p['agent']}, {p['games']} games)"
            for p in players_[:7]))
    return "\n".join(lines)[:1900]
