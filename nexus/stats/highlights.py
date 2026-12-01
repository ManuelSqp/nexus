"""5.00: the moments of a match worth a clip, picked from the coaching report, so they can be cut automatically.

A highlight is a round where the player did something: an ace, a 3k or 4k, a won clutch, or an opening kill
that won the round. The clip runs from a few seconds before the first of the player's kills to a moment
after the last one (3 to 30 seconds, what the clip cutter takes). Reports from before 5.00 don't have the
player's own kill times on the video, so they have no highlights.
"""
from __future__ import annotations

MIN_LEN = 8
MAX_LEN = 30
LEAD_S = 4.0
TAIL_S = 3.0
LIMIT = 6


def _score(pf: dict) -> tuple[float, str, str] | None:
    """(how good, kind, label) of one round, or None."""
    k = int(pf.get("kills") or 0)
    clutch = str(pf.get("clutch") or "")
    won = bool(pf.get("won"))
    if k >= 5:
        return 100.0, "ace", "Ace"
    if clutch.endswith("won"):
        n = clutch.split()[0] if clutch.split() else "clutch"
        return 70.0 + 5 * k, "clutch", f"Clutch {n}" + (f" ({k}k)" if k else "")
    if k >= 3:
        return 40.0 + 10 * k + (5 if won else 0), "multi", f"{k}k" + (" (round won)" if won else "")
    if pf.get("first_kill") and won and k >= 2:
        return 30.0, "opening", f"Opening kill, {k}k"
    return None


def clip_window(times: list[float]) -> tuple[float, int] | None:
    """(start, length) around these kill times, rounded the way the clip cache names files."""
    times = sorted(float(t) for t in times if t is not None)
    if not times:
        return None
    start = max(0.0, times[0] - LEAD_S)
    length = (times[-1] + TAIL_S) - start
    if length > MAX_LEN:                                  # keep the last kills, they're the end of the play
        start = max(0.0, times[-1] + TAIL_S - MAX_LEN)
        length = MAX_LEN
    length = int(round(max(MIN_LEN, length)))
    return round(start, 1), min(MAX_LEN, length)


def pick(report: dict, limit: int = LIMIT) -> list[dict]:
    """[{round, kind, label, t, len, score}] best first."""
    out = []
    for r in (report or {}).get("rounds") or []:
        vod = r.get("vod") or {}
        pf = r.get("player_facts") or {}
        mine = vod.get("your_kills")
        if not mine:
            continue
        s = _score(pf)
        if s is None:
            continue
        w = clip_window(mine)
        if w is None:
            continue
        out.append({"round": int(r.get("number") or 0), "kind": s[1], "label": s[2], "t": w[0], "len": w[1], "score": s[0]})
    out.sort(key=lambda h: (-h["score"], h["round"]))
    return out[:limit]


def file_name(h: dict) -> str:
    """The clip cache's name for this highlight (report_tools.clip_for names clips the same way)."""
    return f"{float(h['t']):.1f}_{float(h['len']):.0f}.mp4"
