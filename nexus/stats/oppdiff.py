"""5.74: what a scouted team did differently against you (an opponent's page, under "You played them"): their comp,
the sites they planted and how fast, in your matches against them, next to what they usually do (the scouting).
Plain data: the scouting summary (stats/scouting.py) and [(Match, their team)] of your matches against them."""
from __future__ import annotations

from collections import Counter


def against_us(items: list) -> dict:
    """{map: {comp: [agents], sites: {site: plants}, plant_s: median or None, games}}"""
    out: dict[str, dict] = {}
    for m, team in items:
        e = out.setdefault(m.map_name, {"comps": Counter(), "sites": Counter(), "times": [], "games": 0})
        e["games"] += 1
        e["comps"][tuple(sorted(p.agent for p in m.players_on(team)))] += 1
        for rnd in m.rounds:
            p = rnd.plant
            if p is not None and rnd.side_of(team) == "attack" and (p.team == team or not p.team):
                e["sites"][p.site or "?"] += 1
                e["times"].append(p.t_round_ms / 1000)
    res = {}
    for mp, e in out.items():
        ts = sorted(e["times"])
        res[mp] = {"comp": list(e["comps"].most_common(1)[0][0]) if e["comps"] else [], "sites": dict(e["sites"]),
                   "plant_s": round(ts[len(ts) // 2]) if ts else None, "games": e["games"]}
    return res


def lines(scouted: dict, vs: dict) -> list[str]:
    out = []
    for mp, v in vs.items():
        usual = ((scouted.get("maps") or {}).get(mp)) or {}
        comps = usual.get("comps") or []
        if comps and v["comp"] and sorted(comps[0]["agents"]) != sorted(v["comp"]):
            out.append(f"{mp}: against you they played {', '.join(v['comp'])}; usually {', '.join(comps[0]['agents'])}.")
        hit = (usual.get("attack") or {}).get("sites_hit") or {}
        tot_u = sum(x.get("plants", 0) for x in hit.values())
        tot_v = sum(v["sites"].values())
        if tot_u >= 3 and tot_v >= 3:
            su = max(hit.items(), key=lambda kv: kv[1].get("plants", 0))[0]
            sv = max(v["sites"].items(), key=lambda kv: kv[1])[0]
            if su != sv:
                out.append(f"{mp}: they planted {sv} most against you ({v['sites'][sv]} of {tot_v}); usually {su}.")
        pu = (usual.get("attack") or {}).get("plant_median_s")
        if pu and v["plant_s"] and abs(v["plant_s"] - pu) >= 12:
            out.append(f"{mp}: they planted {'faster' if v['plant_s'] < pu else 'later'} against you (around {v['plant_s']} s; usually {pu} s).")
    return out
