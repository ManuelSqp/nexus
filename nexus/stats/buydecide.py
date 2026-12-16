"""Buy decisions with real numbers (5.126): what saving, forcing or full buying does, at your rank.

From every match cached on the server (both teams, every round but pistols, the round after a half's switch and
overtime): the team's money before buying (per player: loadout value + credits left, what the buy menu showed),
what the team then bought (stats/rounds.py: eco / force / full) and how it went, this round and the next. A force
that wins this round but leaves you broke for the next shows up as what it is.

  value     rounds won out of this one and the next (0..2): the round's win rate + the next round's
  state     side + money bucket (MONEY): what you could afford
  mark      your team's buy against the best buy in that state, at your rank: good / risky / bad

Lobbies count at their rank (the most common rank among the ten players); the page uses your rank and one around.
Learned once a day into data/cache/buydecide.json, only matches not counted yet.
"""
from __future__ import annotations

import json
import os
import threading
import time
from collections import Counter
from pathlib import Path

from . import heatmaps as hm
from .rounds import kind

VERSION = 1
FILE = "buydecide.json"
REBUILD_S = 24 * 3600
MONEY = ((0, "under 2000"), (2000, "2000–2900"), (2900, "2900–3900"), (3900, "3900–5000"), (5000, "5000+"))
CHOICES = ("eco", "force", "full")
CHOICE_TEXT = {"eco": "Save", "force": "Force", "full": "Full buy"}
MIN_N = 40                 # rounds in a state before its numbers count
GOOD, RISKY = 0.08, 0.20   # value behind the best buy: up to GOOD is fine, up to RISKY risky, more is bad
_lock = threading.Lock()


def bucket(money: float) -> str:
    out = MONEY[0][1]
    for lo, name in MONEY:
        if money >= lo:
            out = name
    return out


def lobby_rank(match) -> str:
    c = Counter(hm.rank_group(p.tier) for p in match.players.values())
    c.pop("", None)
    return c.most_common(1)[0][0] if c else ""


def _skip(n: int) -> bool:
    """1-based round number: the pistol rounds and overtime (everyone gets the same money) are no choice."""
    return n in (1, 13) or n >= 25


def decisions(match) -> list[dict]:
    """Per round and team: {round (0-based), team, side, money, state, choice, won, next_won or None}."""
    out = []
    rounds = match.rounds
    for i, r in enumerate(rounds):
        n = i + 1
        if _skip(n):
            continue
        for team in match.teams:
            stats = [ps for ps in r.stats.values() if ps.team == team]
            if not stats:
                continue
            money = sum(ps.loadout_value + ps.remaining for ps in stats) / len(stats)
            avg = sum(ps.loadout_value for ps in stats) / len(stats)
            ch = kind(n, int(avg))
            if ch not in CHOICES:
                continue
            nxt = rounds[i + 1] if i + 1 < len(rounds) and n not in (12, 24) else None
            out.append({"round": i, "team": team, "side": r.side_of(team), "money": round(money),
                        "state": bucket(money), "choice": ch, "won": int(r.winning_team == team),
                        "next_won": None if nxt is None else int(nxt.winning_team == team)})
    return out


def k(rank: str, side: str, state: str, choice: str) -> str:
    return f"{rank}|{side}|{state}|{choice}"


def learn(cache_dir: Path, load, have: dict | None = None) -> dict:
    t = have if have and have.get("v") == VERSION else {"v": VERSION, "counts": {}, "ids": []}
    seen = set(t["ids"])
    counts = t["counts"]
    for f in sorted((Path(cache_dir) / "matches").glob("*.json")):
        if f.stem in seen:
            continue
        seen.add(f.stem)
        try:
            m = load(f)
        except Exception:                          # noqa: BLE001 (a broken cache file: skip it)
            continue
        if len(m.teams) != 2 or not m.rounds:
            continue
        rank = lobby_rank(m)
        for d in decisions(m):
            c = counts.setdefault(k(rank, d["side"], d["state"], d["choice"]), [0, 0, 0, 0])
            c[0] += 1
            c[1] += d["won"]
            if d["next_won"] is not None:
                c[2] += 1
                c[3] += d["next_won"]
    t["ids"] = sorted(seen)
    t["at"] = time.time()
    return t


def path(cache_dir: Path) -> Path:
    return Path(cache_dir) / FILE


def table(cache_dir: Path) -> dict | None:
    try:
        return json.loads(path(cache_dir).read_text())
    except (OSError, ValueError):
        return None


def refresh(cache_dir: Path, load, force: bool = False) -> dict | None:
    if not _lock.acquire(blocking=False):
        return None
    try:
        cur = table(cache_dir)
        if cur and not force and time.time() - cur.get("at", 0) < REBUILD_S:
            return cur
        t = learn(cache_dir, load, cur)
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        tmp = path(cache_dir).with_suffix(".tmp")
        tmp.write_text(json.dumps(t))
        os.replace(tmp, path(cache_dir))
        return t
    finally:
        _lock.release()


def numbers(t: dict | None, ranks: set[str], side: str, state: str, choice: str) -> dict:
    """{n, win, next, value} for a state and choice at these ranks (rates 0..1, value 0..2), n=0 if never seen."""
    n = w = nn = nw = 0
    for rank in ranks:
        c = ((t or {}).get("counts") or {}).get(k(rank, side, state, choice))
        if c:
            n, w, nn, nw = n + c[0], w + c[1], nn + c[2], nw + c[3]
    if not n:
        return {"n": 0, "win": None, "next": None, "value": None}
    win = w / n
    nxt = nw / nn if nn else None
    return {"n": n, "win": win, "next": nxt, "value": win + (nxt if nxt is not None else win)}


def grid(t: dict | None, ranks: set[str]) -> dict:
    """side -> [{state, choices: {choice: numbers}, best}] for the page."""
    out = {}
    for side in ("attack", "defense"):
        rows = []
        for _, state in MONEY:
            cs = {c: numbers(t, ranks, side, state, c) for c in CHOICES}
            ok = {c: v for c, v in cs.items() if v["n"] >= MIN_N}
            best = max(ok, key=lambda c: ok[c]["value"]) if len(ok) >= 2 else None
            if any(v["n"] for v in cs.values()):
                rows.append({"state": state, "choices": cs, "best": best})
        out[side] = rows
    return out


def mark(t: dict | None, ranks: set[str], d: dict) -> dict | None:
    """Your team's buy in one round against the best buy in its state; None when there's too little data."""
    cs = {c: numbers(t, ranks, d["side"], d["state"], c) for c in CHOICES}
    ok = {c: v for c, v in cs.items() if v["n"] >= MIN_N}
    if d["choice"] not in ok or len(ok) < 2:
        return None
    best = max(ok, key=lambda c: ok[c]["value"])
    gap = ok[best]["value"] - ok[d["choice"]]["value"]
    verdict = "good" if gap <= GOOD else ("risky" if gap <= RISKY else "bad")
    return {"verdict": verdict, "gap": gap, "best": best, "yours": ok[d["choice"]], "best_n": ok[best]}


def match_marks(match, puuid: str, t: dict | None, ranks: set[str]) -> list[dict]:
    """Your team's buys in one match, each marked (rounds without enough data are left out)."""
    team = match.team_of(puuid)
    out = []
    for d in decisions(match):
        if d["team"] != team:
            continue
        m = mark(t, ranks, d)
        if m:
            out.append({**d, **m})
    return out


def summary(marks: list[dict]) -> dict:
    c = Counter(m["verdict"] for m in marks)
    return {"good": c["good"], "risky": c["risky"], "bad": c["bad"], "n": len(marks),
            "lost": round(sum(m["gap"] for m in marks if m["verdict"] != "good"), 1)}


def line(m: dict) -> str:
    """One plain sentence for a marked buy."""
    yours, best = m["yours"], m["best_n"]

    def pct(x):
        return f"{x:.0%}" if x is not None else "–"
    s = (f"{CHOICE_TEXT[m['choice']]} with about {m['money']} each: {pct(yours['win'])} won this round, "
         f"{pct(yours['next'])} the next")
    if m["best"] != m["choice"]:
        s += f"; {CHOICE_TEXT[m['best']].lower()} wins {pct(best['win'])} and {pct(best['next'])}"
    return s
