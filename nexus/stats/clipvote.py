"""5.74: clip of the week (Team › Clips): the clips your players shared from 3D replays this week; everyone votes for
one; on Monday the winner of last week goes to the team's #clips channel on Discord. Plain data."""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta


def week_key(d: date) -> str:
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def week_start(d: date) -> float:
    m = d - timedelta(days=d.weekday())
    return datetime(m.year, m.month, m.day).timestamp()


def tally(votes: dict[str, str]) -> list[tuple[str, int]]:
    """{uid: clip id} -> [(clip id, votes)], most first."""
    return Counter(votes.values()).most_common()


def winner(votes: dict[str, str], clips: list[dict]) -> dict | None:
    """The clip with the most votes (on a tie: the earlier one); None without votes."""
    by = {c["id"]: c for c in clips}
    t = [(cid, n) for cid, n in tally(votes) if cid in by]
    if not t:
        return None
    top = max(n for _, n in t)
    best = sorted((by[cid] for cid, n in t if n == top), key=lambda c: c["at"])[0]
    return {**best, "votes": top}
