"""Agent & map suggestions (5.110): which of your agents works best on which map, and where to play something else.

Per map and agent, from your games: games, wins, win rate, and your average match score (0-1000 against each
lobby, stats/power.py; 500 = the lobby's average). The score decides, because a win also depends on four other
players; the win rate is shown next to it. Few games say little, so each agent's score on a map is pulled toward
your overall average with that agent (PRIOR games' worth), and an agent needs MIN_GAMES on a map to count.

Per map:
- best: the agent with the highest (pulled) score there;
- switch: when you play another agent there most and the best one is clearly better (SWITCH_GAP points, with at
  least MIN_GAMES games of it), "play <best> more on <map>";
- try: for a map with few games of yours, your strongest agents overall that teams at your level pick there
  (the local meta: all ten players of the matches on this server), so the suggestion fits the map.
"""
from __future__ import annotations

from collections import defaultdict

from . import power
from .aggregate import RANKED, smooth

MIN_GAMES = 3            # games of an agent on a map before it counts as "best" there
PRIOR = 3.0              # games' worth of your overall average with that agent, to steady a few games
SWITCH_GAP = 40          # score points between your most played and your best agent on a map to suggest a switch
FEW_ON_MAP = 3           # fewer games than this on a map: suggest agents to try there
META_SHARE = 0.15        # an agent picked by at least this share of teams at your level on that map
TOP_OVERALL = 3


def _stats(rows: list[dict]) -> dict:
    n = len(rows)
    wins = sum(1 for r in rows if r.get("won") == 1.0)
    rated = [x["rating"] for x in map(power.row_rating, rows) if x]
    return {"games": n, "wins": wins, "wr": wins / n if n else 0.0, "wr_s": smooth(wins, n),
            "score": sum(rated) / len(rated) if rated else None, "rated": len(rated)}


def suggestions(rows: list[dict], meta: dict | None = None) -> dict:
    """rows: your game rows (any queue; only ranked ones are used). meta: aggregate.local_meta() (optional).
    -> {"maps": [{map, games, wr, agents: [...], best, most, switch, try}], "top": [...], "lines": [text, ...]}"""
    rows = [r for r in rows if r.get("queue") in RANKED and r.get("agent") and r.get("map")]
    by_agent: dict[str, list[dict]] = defaultdict(list)
    by_map: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        by_agent[r["agent"]].append(r)
        by_map[r["map"]][r["agent"]].append(r)
    overall = {a: _stats(rs) for a, rs in by_agent.items()}
    mine = [s["score"] for s in overall.values() if s["score"] is not None]
    base = sum(mine) / len(mine) if mine else power.RATING_MID

    def pulled(agent: str, s: dict) -> float | None:
        if s["score"] is None:
            return None
        prior = overall[agent]["score"] if overall[agent]["score"] is not None else base
        return (s["score"] * s["rated"] + prior * PRIOR) / (s["rated"] + PRIOR)

    top = sorted(({"agent": a, **s, "adj": pulled(a, s)} for a, s in overall.items()
                  if s["games"] >= 5 and s["score"] is not None), key=lambda x: -x["adj"])[:TOP_OVERALL]
    maps, lines = [], []
    for m, per in sorted(by_map.items(), key=lambda kv: -sum(len(v) for v in kv[1].values())):
        all_rows = [r for rs in per.values() for r in rs]
        ms = _stats(all_rows)
        agents = sorted(({"agent": a, **_stats(rs)} for a, rs in per.items()), key=lambda x: -x["games"])
        for x in agents:
            x["adj"] = pulled(x["agent"], x)
        counted = [x for x in agents if x["games"] >= MIN_GAMES and x["adj"] is not None]
        best = max(counted, key=lambda x: x["adj"]) if counted else None
        most = agents[0] if agents else None
        switch = None
        if best and most and best is not most and most["adj"] is not None and best["adj"] - most["adj"] >= SWITCH_GAP:
            switch = {"from": most["agent"], "to": best["agent"], "gain": round(best["adj"] - most["adj"])}
            lines.append(f"{m}: play {best['agent']} more. Your score with it there is {best['adj']:.0f} "
                         f"({best['games']} games, {best['wr']:.0%} won), with {most['agent']}, your most played, "
                         f"{most['adj']:.0f} ({most['games']} games).")
        tries = []
        if ms["games"] < FEW_ON_MAP and meta and m in meta:
            popular = {a["agent"] for a in meta[m].get("agents", []) if a.get("share", 0) >= META_SHARE}
            tries = [t["agent"] for t in top if t["agent"] in popular][:2]
            if tries:
                lines.append(f"{m}: only {ms['games']} game{'s' if ms['games'] != 1 else ''} so far. "
                             f"{' or '.join(tries)} fit{'s' if len(tries) == 1 else ''}: among your strongest agents "
                             f"and often picked there at your level.")
        maps.append({"map": m, **ms, "agents": agents, "best": best, "most": most, "switch": switch, "try": tries})
    return {"maps": maps, "top": top, "lines": lines, "base": round(base)}
