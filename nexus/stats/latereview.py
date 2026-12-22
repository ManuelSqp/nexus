"""Clutch & post-plant review (5.112): every late round of yours, one by one, from the cached match data.

- **Clutch**: you are the last one of your team alive against X enemies (1vX), the moment it starts; won or lost,
  the kills you made from then on and whether you survived.
- **Post-plant** (your team planted on attack while you were alive) and **retake** (they planted on defense while
  you were alive): how many were alive on each side at the plant (3v2 ...), won or lost.

Summaries: clutches won per X, post-plants and retakes won by man advantage at the plant (ahead, even, behind), and
lines worth saying (e.g. post-plants lost while ahead). Each situation links to its match: the report when there is
one, else the coach page. (stats/clutches.py is something else: clutches from replays as aim drills.)
"""
from __future__ import annotations

from pathlib import Path

from ..models import Match
from . import permatch
from .evidence import Tip

MAX_MATCHES = 120              # the newest games with full data that are read
MIN_FOR_LINE = 5               # situations of a kind before a line about it


def situations(match: Match, puuid: str) -> list[dict]:
    """This player's clutches, post-plants and retakes in one match, by round."""
    me = match.players.get(puuid)
    if me is None:
        return []
    team = me.team
    opp = next((t for t in match.teams if t != team), "")
    out = []
    for idx, rnd in enumerate(match.rounds):
        side = rnd.side_of(team)
        won = rnd.winning_team == team
        alive = {team: {p.puuid for p in match.players_on(team)}, opp: {p.puuid for p in match.players_on(opp)}}
        kills = sorted(rnd.kills, key=lambda k: k.t_round_ms)
        my_death, clutch = None, None
        plant_t = rnd.plant.t_round_ms if rnd.plant else None
        at_plant = None
        for k in kills:
            if plant_t is not None and at_plant is None and k.t_round_ms > plant_t:
                at_plant = (len(alive[team]), len(alive[opp]))
            for t in alive.values():
                t.discard(k.victim)
            if k.victim == puuid and my_death is None:
                my_death = k.t_round_ms
            if clutch is None and my_death is None and alive[team] == {puuid} and alive[opp]:
                clutch = {"vs": len(alive[opp]), "t": k.t_round_ms}
        if plant_t is not None and at_plant is None:
            at_plant = (len(alive[team]), len(alive[opp]))
        base = {"round": idx + 1, "side": side, "won": won}
        if clutch:
            after = [k for k in kills if k.t_round_ms >= clutch["t"]]
            out.append({**base, "kind": "clutch", "label": f"1v{clutch['vs']}", "vs": clutch["vs"],
                        "kills": sum(1 for k in after if k.killer == puuid), "survived": my_death is None,
                        "t": round(clutch["t"] / 1000)})
        if plant_t is not None and (my_death is None or my_death > plant_t) and at_plant:
            ours, theirs = at_plant
            out.append({**base, "kind": "postplant" if side == "attack" else "retake", "label": f"{ours}v{theirs}",
                        "diff": ours - theirs, "t": round(plant_t / 1000)})
    return out


def _bucket(items: list[dict]) -> dict:
    n = len(items)
    w = sum(1 for x in items if x["won"])
    return {"n": n, "won": w, "rate": w / n if n else None}


def review(rows: list[dict], cache_dir: Path, puuid: str, load, links=None) -> dict:
    """rows: your game rows, newest first; load(path) -> Match; links(match_id) -> URL of its report or coach page.
    -> {"items" (newest first), "clutch": {X: bucket}, "postplant"/"retake": {ahead/even/behind: bucket}, "lines"}"""
    items, n = [], 0
    for r in rows:
        if r.get("source") != "full" or not r.get("match_id"):
            continue
        f = Path(cache_dir) / "matches" / f"{r['match_id']}.json"
        if not f.is_file():
            continue
        def compute(f=f):
            try:
                m = load(f)
            except Exception:                         # noqa: BLE001 (a broken cache file: skip it)
                return None, False
            return (situations(m, puuid) if puuid in m.players else None), True
        sits = permatch.cached("late", f, puuid, compute)                    # 5.128
        if sits is None:
            continue
        for s in sits:
            items.append({**s, "match_id": r["match_id"], "map": r.get("map", ""), "agent": r.get("agent", ""),
                          "date": str(r.get("started_at", ""))[:10], "url": links(r["match_id"]) if links else ""})
        n += 1
        if n >= MAX_MATCHES:
            break
    cl = [x for x in items if x["kind"] == "clutch"]
    pp = [x for x in items if x["kind"] == "postplant"]
    rt = [x for x in items if x["kind"] == "retake"]

    def by_diff(xs):
        return {"ahead": _bucket([x for x in xs if x["diff"] > 0]), "even": _bucket([x for x in xs if x["diff"] == 0]),
                "behind": _bucket([x for x in xs if x["diff"] < 0])}
    out = {"items": items, "matches": n, "clutch": {v: _bucket([x for x in cl if x["vs"] == v]) for v in range(1, 6)},
           "clutch_all": _bucket(cl), "postplant": by_diff(pp), "postplant_all": _bucket(pp),
           "retake": by_diff(rt), "retake_all": _bucket(rt), "lines": []}
    ref = lambda xs: [(x["match_id"], x["round"], x["map"]) for x in xs if not x["won"]]  # noqa: E731 (newest first, the lost ones)
    a = out["postplant"]["ahead"]
    if a["n"] >= MIN_FOR_LINE and a["rate"] < 0.7:
        out["lines"].append(Tip(f"Post-plants with more of you alive: you won only {a['won']} of {a['n']}. Holding the "
                            "plant (crossfires, playing for time, not peeking) is where those rounds go.", a["n"], "rounds",
                                ref(x for x in pp if x["diff"] > 0)))
    one = out["clutch"][1]
    if one["n"] >= MIN_FOR_LINE and one["rate"] < 0.5:
        out["lines"].append(Tip(f"1v1s: {one['won']} of {one['n']} won. Worth practising that duel, and the info before it.",
                                one["n"], "clutches", ref(x for x in cl if x["vs"] == 1)))
    ev = out["retake"]["even"]
    if ev["n"] >= MIN_FOR_LINE and ev["rate"] < 0.35:
        out["lines"].append(Tip(f"Retakes with even numbers: {ev['won']} of {ev['n']} won. Retake together, utility first.",
                                ev["n"], "rounds", ref(x for x in rt if x["diff"] == 0)))
    lost_alive = sum(1 for x in cl if x["survived"] and not x["won"])
    if lost_alive >= 3:
        out["lines"].append(Tip(f"{lost_alive} lost clutches you survived: the spike went off or got defused while you were "
                            "alive. Keep an eye on the timer.", len(cl), "clutches",
                                ref(x for x in cl if x["survived"])))
    return out
