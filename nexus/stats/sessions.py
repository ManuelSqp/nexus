"""When you play well (4.17): sessions, time of day, weekday and losing streaks.

Ideas from stats tools of other games (e.g. Mobalytics' consistency / tilt and daily activity): the same player
wins at different rates depending on when and how long they play. From the games Nexus already has:

- **game in the session**: a session is a run of games with less than SESSION_GAP_MIN minutes between the end
  of one and the start of the next; win rate and ACS of the 1st, 2nd, 3rd ... game;
- **after losses**: win rate of the next game after 0 / 1 / 2+ losses in a row in the same session (tilt);
- **time of day** and **weekday** (the server's local time);
- **a stop hint** when the numbers show a clear drop with enough games behind it.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from .evidence import confidence

SESSION_GAP_MIN = 75
MATCH_MIN = 40                   # a game counts as ~40 minutes when the row has no length
MIN_BUCKET = 8                   # games a bucket needs before it's compared
DROP = 0.10                      # a win-rate drop this big (10 points) is worth a hint
DAY_PARTS = (("morning", "Morning", 5, 12), ("afternoon", "Afternoon", 12, 18),
             ("evening", "Evening", 18, 22), ("night", "Late", 22, 29))
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _local(r: dict) -> datetime | None:
    try:
        return datetime.fromisoformat(str(r.get("started_at") or "").replace("Z", "+00:00")).astimezone()
    except ValueError:
        return None


def _bucket(rs: list[dict]) -> dict:
    n = len(rs)
    return {"games": n, "wr": sum(r.get("won", 0) for r in rs) / n if n else None,
            "acs": sum(r.get("acs", 0) for r in rs) / n if n else None, "confidence": confidence(n, 20)}


def sessions(rows: list[dict]) -> list[list[dict]]:
    """Games grouped into sessions, oldest first."""
    timed = sorted(((d, r) for r in rows if (d := _local(r)) is not None), key=lambda x: x[0])
    out: list[list[dict]] = []
    end = None
    for d, r in timed:
        if end is None or d - end > timedelta(minutes=SESSION_GAP_MIN):
            out.append([])
        out[-1].append(r)
        mins = (r.get("length_s") or 0) / 60 or MATCH_MIN
        end = d + timedelta(minutes=mins)
    return out


def analyse(rows: list[dict]) -> dict | None:
    """{by_game: [...], after_losses: [...], by_time: [...], by_day: [...], sessions, avg_len, hints: [...]}."""
    rows = [r for r in rows if r.get("won") is not None]
    if len(rows) < 10:
        return None
    ss = sessions(rows)
    by_game: dict[int, list[dict]] = {}
    after: dict[int, list[dict]] = {0: [], 1: [], 2: []}
    for s in ss:
        streak = 0
        for i, r in enumerate(s):
            by_game.setdefault(min(i + 1, 5), []).append(r)
            if i:
                after[min(streak, 2)].append(r)
            streak = streak + 1 if not r.get("won") else 0
    by_time: dict[str, list[dict]] = {k: [] for k, *_ in DAY_PARTS}
    by_day: dict[int, list[dict]] = {i: [] for i in range(7)}
    for r in rows:
        d = _local(r)
        if d is None:
            continue
        h = d.hour if d.hour >= 5 else d.hour + 24
        for k, _, a, b in DAY_PARTS:
            if a <= h < b:
                by_time[k].append(r)
        by_day[(d - timedelta(hours=5)).weekday()].append(r)        # a game at 01:00 belongs to the evening before
    out = {
        "by_game": [{"key": n, "label": f"{n}{'+' if n == 5 else ''}. game", **_bucket(by_game[n])} for n in sorted(by_game)],
        "after_losses": [{"key": k, "label": ("after a win / first game" if k == 0 else
                                              "after 1 loss" if k == 1 else "after 2+ losses in a row"), **_bucket(after[k])}
                         for k in (0, 1, 2) if after[k]],
        "by_time": [{"key": k, "label": lab, **_bucket(by_time[k])} for k, lab, *_ in DAY_PARTS if by_time[k]],
        "by_day": [{"key": i, "label": WEEKDAYS[i], **_bucket(by_day[i])} for i in range(7) if by_day[i]],
        "sessions": len(ss), "avg_len": round(sum(len(s) for s in ss) / len(ss), 1) if ss else 0,
        "overall": _bucket(rows),
    }
    out["hints"] = hints(out)
    return out


def hints(a: dict) -> list[str]:
    """Plain lines where the numbers show a clear difference (enough games on both sides)."""
    out = []
    g = {b["key"]: b for b in a["by_game"]}
    early = [b for k, b in g.items() if k <= 3]
    late = [b for k, b in g.items() if k >= 4]
    ne, nl = sum(b["games"] for b in early), sum(b["games"] for b in late)
    if ne >= MIN_BUCKET and nl >= MIN_BUCKET:
        we = sum(b["wr"] * b["games"] for b in early) / ne
        wl = sum(b["wr"] * b["games"] for b in late) / nl
        if we - wl >= DROP:
            out.append(f"From the 4th game of a session the win rate drops from {we:.0%} to {wl:.0%} "
                       f"({nl} games): stopping after 3 games is worth trying")
    al = {b["key"]: b for b in a["after_losses"]}
    if 0 in al and 2 in al and al[2]["games"] >= MIN_BUCKET and al[0]["games"] >= MIN_BUCKET:
        if al[0]["wr"] - al[2]["wr"] >= DROP:
            out.append(f"After 2 losses in a row only {al[2]['wr']:.0%} of the next games are won "
                       f"({al[2]['games']} games, otherwise {al[0]['wr']:.0%}): a break after two losses is worth trying")
    t = [b for b in a["by_time"] if b["games"] >= MIN_BUCKET]
    if len(t) >= 2:
        best, worst = max(t, key=lambda b: b["wr"]), min(t, key=lambda b: b["wr"])
        if best["wr"] - worst["wr"] >= DROP + 0.05:
            out.append(f"Best time: {best['label'].lower()} ({best['wr']:.0%} of {best['games']} games won), "
                       f"weakest: {worst['label'].lower()} ({worst['wr']:.0%} of {worst['games']})")
    return out


def facts(rows: list[dict]) -> dict | None:
    """Compact block for the coach."""
    a = analyse(rows)
    if not a:
        return None
    pct = lambda v: None if v is None else f"{v:.0%}"     # noqa: E731
    return {"sessions": a["sessions"], "games_per_session": a["avg_len"],
            "win_rate_by_game_in_session": {b["label"]: f"{pct(b['wr'])} of {b['games']}" for b in a["by_game"]},
            "win_rate_after_losses": {b["label"]: f"{pct(b['wr'])} of {b['games']}" for b in a["after_losses"]},
            "win_rate_by_time_of_day": {b["label"]: f"{pct(b['wr'])} of {b['games']}" for b in a["by_time"]},
            "hints": a["hints"]}


# ---------------------------------------------------------------- 5.57: "take a break?" during a session
BREAK_AFTER = 2                  # losses in a row in tonight's session before the nudge
BREAK_FRESH_MIN = 90             # the last game ended at most this long ago (you're probably still playing)


def break_nudge(rows: list[dict], now: datetime | None = None) -> dict | None:
    """When the current session ends on BREAK_AFTER or more losses in a row: {"losses", "games", "after" (your win
    rate after 2+ losses in a row), "overall", "text"} for a push; None otherwise."""
    now = now or datetime.now().astimezone()
    ss = sessions(rows)
    if not ss:
        return None
    cur = ss[-1]
    last = _local(cur[-1])
    if last is None or now - last > timedelta(minutes=BREAK_FRESH_MIN + MATCH_MIN):
        return None
    losses = 0
    for r in reversed(cur):
        if r.get("won"):
            break
        losses += 1
    if losses < BREAK_AFTER:
        return None
    a = analyse(rows) or {}
    after = next((b for b in a.get("after_losses", []) if b["key"] == 2), None)
    overall = (a.get("overall") or {}).get("wr")
    out = {"losses": losses, "games": len(cur), "after": None, "overall": overall}
    if after and after["games"] >= MIN_BUCKET and overall is not None and after["wr"] is not None:
        out["after"] = after["wr"]
        out["text"] = (f"{losses} losses in a row tonight. After 2 losses in a row you win {after['wr']:.0%} of the next "
                       f"games (usually {overall:.0%}). A short break?")
    else:
        out["text"] = f"{losses} losses in a row tonight ({len(cur)} games). A short break before the next one?"
    return out


# ---------------------------------------------------------------- 5.111: your last session in one card (Home)
AFTER_LOSS_GAP = 60      # score points lower after a loss than after a win: worth saying


def last_session(rows: list[dict], rank_pts: list[dict] | None = None, now: datetime | None = None) -> dict | None:
    """Your newest session (games less than SESSION_GAP_MIN apart): games, wins, RR change (from the rank history:
    the RR changes of its games, or the points before and after), your average match score (0-1000), the best and
    the worst game, how you played after a loss there, and whether it ended on a losing run. -> dict or None."""
    from . import power
    ss = sessions(rows)
    if not ss:
        return None
    cur = ss[-1]
    now = now or datetime.now().astimezone()
    start, end = _local(cur[0]), _local(cur[-1])
    ids = {r.get("match_id") for r in cur}
    rr = None
    if rank_pts:
        ch = [p["change"] for p in rank_pts if p.get("match_id") in ids and p.get("change") is not None]
        if ch:
            rr = sum(ch)
        else:
            before = [p for p in rank_pts if str(p.get("date", "")) < str(cur[0].get("started_at", ""))]
            inside = [p for p in rank_pts if p.get("match_id") in ids]
            if before and inside:
                rr = round(inside[-1]["pts"] - before[-1]["pts"])
    games = []
    for r in cur:
        x = power.row_rating(r)
        games.append({"match_id": r.get("match_id"), "map": r.get("map", ""), "agent": r.get("agent", ""),
                      "won": r.get("won"), "score": r.get("score", ""), "kda": f"{r.get('kills', 0)}/{r.get('deaths', 0)}/{r.get('assists', 0)}",
                      "rating": x["rating"] if x else None, "place": power.place_text(x)})
    rated = [g for g in games if g["rating"] is not None]
    wins = sum(1 for g in games if g["won"] == 1.0)
    out = {"date": start.strftime("%d.%m.%Y") if start else "", "start": start.strftime("%H:%M") if start else "",
           "end": end.strftime("%H:%M") if end else "", "games": len(games), "wins": wins, "losses": len(games) - wins,
           "rr": rr, "avg": round(sum(g["rating"] for g in rated) / len(rated)) if rated else None,
           "best": max(rated, key=lambda g: g["rating"]) if len(rated) >= 2 else None,
           "worst": min(rated, key=lambda g: g["rating"]) if len(rated) >= 2 else None,
           "ago_h": round((now - end).total_seconds() / 3600, 1) if end else None, "lines": []}
    after_l = [b["rating"] for a, b in zip(games, games[1:]) if a["won"] == 0.0 and b["rating"] is not None]
    after_w = [b["rating"] for a, b in zip(games, games[1:]) if a["won"] == 1.0 and b["rating"] is not None]
    if len(after_l) >= 2 and len(after_w) >= 2:
        al, aw = sum(after_l) / len(after_l), sum(after_w) / len(after_w)
        if aw - al >= AFTER_LOSS_GAP:
            out["lines"].append(f"After a loss you played worse: score {al:.0f} in the next game, {aw:.0f} after a win.")
        elif al - aw >= AFTER_LOSS_GAP:
            out["lines"].append(f"You bounced back after losses: score {al:.0f} in the next game, {aw:.0f} after a win.")
    tail = 0
    for g in reversed(games):
        if g["won"] != 0.0:
            break
        tail += 1
    if tail >= BREAK_AFTER:
        out["lines"].append(f"It ended on {tail} losses in a row: next time, a break after {BREAK_AFTER}.")
    if len(games) >= 6 and len(rated) >= 6:
        first, second = rated[: len(rated) // 2], rated[len(rated) // 2:]
        f, s2 = sum(g["rating"] for g in first) / len(first), sum(g["rating"] for g in second) / len(second)
        if f - s2 >= AFTER_LOSS_GAP:
            out["lines"].append(f"Your second half was weaker ({s2:.0f} against {f:.0f}): {len(first)} games may be a "
                                "better length for you.")
    return out


# ---------------------------------------------------------------- 5.71: sleep (opt-in, Practice › Today)
SLEEP_BINS = (("short", "under 6 h", 0, 6), ("mid", "6–7½ h", 6, 7.5), ("long", "7½ h or more", 7.5, 24))


def play_day(r: dict) -> str | None:
    """The day a game counts for (a game before 05:00 counts for the evening before): ISO date."""
    d = _local(r)
    return (d - timedelta(hours=5)).date().isoformat() if d else None


def by_sleep(rows: list[dict], sleep: dict[str, float]) -> list[dict] | None:
    """Your games by how long you slept the night before (the hours you logged for that day). None below 10 games
    with a logged night."""
    rows = [r for r in rows if r.get("won") is not None]
    bins: dict[str, list[dict]] = {k: [] for k, *_ in SLEEP_BINS}
    for r in rows:
        h = sleep.get(play_day(r) or "")
        if h is None:
            continue
        for k, _lab, a, b in SLEEP_BINS:
            if a <= h < b:
                bins[k].append(r)
    if sum(len(v) for v in bins.values()) < 10:
        return None
    return [{"key": k, "label": lab, **_bucket(bins[k])} for k, lab, *_ in SLEEP_BINS if bins[k]]
