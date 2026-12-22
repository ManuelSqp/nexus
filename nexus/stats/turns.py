"""5.140.0: how your matches turn: rounds thrown with more players alive, the score at which matches tip, and the
moments a timeout would have been worth it. Plain match data, for one player's matches or the team's together."""
from __future__ import annotations

from pathlib import Path

from . import permatch
from .evidence import Tip

GAP = 2                      # this many players more alive: an advantage
LEADS = (3, 5, 7)            # rounds ahead (or behind) at some point in the match
RUN = 3                      # lost rounds in a row: time for a timeout
MIN_MATCHES = 5
FULL = 13                    # rounds to win: shorter modes (Swiftplay) are left out


def one(match, team: str, me: str = "") -> dict | None:
    """What one match needs to keep: {map, at, won: [0/1 per round], thrown: [...], up: rounds with an advantage}."""
    if not match.rounds or max(match.team_rounds_won.values(), default=0) < FULL:
        return None
    ours = {p.puuid: p.name for p in match.players_on(team)}
    if not ours:
        return None
    out = {"map": match.map_name, "at": match.started_at or "", "id": match.match_id, "thrown": [], "up": 0,
           "won": [int(r.winning_team == team) for r in match.rounds]}
    for r in match.rounds:
        us, them, best, peak, idx = 5, 5, 0, "", -1
        ks = sorted(r.kills, key=lambda k: k.t_round_ms)
        for i, k in enumerate(ks):
            if k.victim in ours:
                us -= 1
            else:
                them -= 1
            if them >= 0 and us - them > best:
                best, peak, idx = us - them, f"{us}v{them}", i
        if best < GAP:
            continue
        out["up"] += 1
        if r.winning_team == team:
            continue
        after = [k for k in ks[idx + 1:] if k.victim in ours]
        alive = me not in {k.victim for k in ks[:idx + 1]}
        gap = [b.t_round_ms - a.t_round_ms for a, b in zip(after, after[1:])]
        why = ("the clock or the spike" if not after else
               "you died one after the other" if len(after) >= 2 and min(gap) > 4000 else
               "two or more died within 4 seconds" if len(after) >= 2 else "one died, then it slipped away")
        out["thrown"].append({"round": r.number, "side": r.side_of(team), "best": peak, "first": ours.get(after[0].victim, "") if after else "",
                              "me_first": bool(after) and after[0].victim == me, "alive": alive, "planted": bool(r.plant), "why": why})
    return out


def for_player(rows: list[dict], cache_dir: Path, puuid: str, load, limit: int = 120) -> list[dict]:
    """The player's matches with round data, newest first."""
    out = []
    for r in rows:
        f = Path(cache_dir) / "matches" / f"{r.get('match_id')}.json"
        if len(out) >= limit or r.get("source") != "full" or not r.get("match_id") or not f.is_file():
            continue

        def compute(f=f):
            try:
                m = load(f)
                return one(m, m.team_of(puuid), puuid), True
            except Exception:                            # noqa: BLE001 (a broken cache file: skip it)
                return None, False
        x = permatch.cached("turns", f, puuid, compute)
        if x:
            out.append(x)
    return sorted(out, key=lambda x: x["at"], reverse=True)


def _line(won: list[int]) -> list[int]:
    """The lead after each round."""
    out, d = [], 0
    for w in won:
        d += 1 if w else -1
        out.append(d)
    return out


def analyse(ms: list[dict]) -> dict | None:
    """-> {"n", "thrown": {up, n, share, me_first, why: [(text, n)], last: [...]}, "leads": [{lead, n, won, share}],
    "behind": [...], "tip": lines, "runs": {n, next_lost, base}, "timeouts": [...]}; None without matches."""
    if not ms:
        return None
    up = sum(m["up"] for m in ms)
    th = [dict(t, map=m["map"], at=m["at"][:10], id=m["id"]) for m in ms for t in m["thrown"]]
    whys: dict[str, int] = {}
    for t in th:
        whys[t["why"]] = whys.get(t["why"], 0) + 1
    final = [(m, _line(m["won"])) for m in ms]
    decided = [(m, ln) for m, ln in final if ln[-1] != 0]
    leads, behind = [], []
    for n in LEADS:
        a = [ln[-1] > 0 for _, ln in decided if max(ln) >= n]
        b = [ln[-1] > 0 for _, ln in decided if min(ln) <= -n]
        for dst, xs in ((leads, a), (behind, b)):
            if xs:
                dst.append({"lead": n, "n": len(xs), "won": sum(xs), "share": sum(xs) / len(xs)})
    nxt = [m["won"][i] for m in ms for i in range(RUN, len(m["won"])) if not any(m["won"][i - RUN:i])]
    every = [w for m in ms for w in m["won"]]
    timeouts = []
    for m, ln in decided:
        if ln[-1] > 0:
            continue
        w, runs, i = m["won"], [], 0
        while i < len(w):
            j = i
            while j < len(w) and not w[j]:
                j += 1
            if j - i > RUN:                              # it went on after the third: calling one would have been in time
                runs.append((j - i, i))
            i = max(j, i + 1)
        if runs:
            n, i = max(runs)
            us = sum(w[:i + RUN])
            timeouts.append({"map": m["map"], "at": m["at"][:10], "id": m["id"], "round": i + RUN, "score": f"{us}–{i + RUN - us}",
                             "run": n, "before": f"{sum(w[:i])}–{i - sum(w[:i])}", "final": f"{sum(w)}–{len(w) - sum(w)}"})
    lines = []
    big = next((x for x in reversed(leads) if x["n"] >= MIN_MATCHES and x["share"] < 0.8), None)
    if big:
        lines.append(Tip(f"With a lead of {big['lead']} or more you still lost {big['n'] - big['won']} of {big['n']} matches.", big["n"], "matches"))
    back = next((x for x in reversed(behind) if x["n"] >= MIN_MATCHES and x["share"] >= 0.2), None)
    if back:
        lines.append(Tip(f"You came back from {back['lead']} or more behind in {back['won']} of {back['n']} matches: don't give up early.", back["n"], "matches"))
    if len(nxt) >= 10:
        lost, base = 1 - sum(nxt) / len(nxt), 1 - sum(every) / len(every)
        if lost - base >= 0.08:
            lines.append(Tip(f"After {RUN} lost rounds in a row you lose the next one {lost:.0%} of the time (usually {base:.0%}): that's the moment to stop and talk.",
                             len(nxt), "rounds"))
    return {"n": len(ms), "lines": lines, "leads": leads, "behind": behind,
            "thrown": {"up": up, "n": len(th), "share": len(th) / up if up else None, "me_first": sum(t["me_first"] for t in th),
                       "why": sorted(whys.items(), key=lambda x: -x[1]), "last": sorted(th, key=lambda t: t["at"], reverse=True)[:12]},
            "runs": {"n": len(nxt), "lost": 1 - sum(nxt) / len(nxt) if nxt else None, "base": 1 - sum(every) / len(every) if every else None},
            "timeouts": timeouts[:10]}
