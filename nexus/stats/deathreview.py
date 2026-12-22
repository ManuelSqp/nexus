"""Why you died, across all your games (5.115): what each death cost, and whether anyone could trade you.

From each full game's kills (HenrikDev gives every player's position at every kill), per death of yours:
- **cost**: the win chance your team lost (stats/winprob.py), so the deaths that mattered come first;
- **nearest teammate**: how far the closest living teammate stood when you died;
- **isolated**: no teammate within TRADE_M, so nobody could trade you;
- **traded**: a teammate killed your killer within TRADE_S;
- **where**: the map's callout (valorant-api.com's callout points).

Summaries: your share of isolated deaths, what they cost against the others, and the callouts where you die most
(with how often alone there), so "die less" becomes "on Bind B you peek alone".
For the single replay with the game's 3D map there's more (who saw whom first, how many angles): stats/sight.py.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from . import permatch, winprob
from .evidence import Tip

TRADE_M = 15.0               # a teammate this close (metres) can usually trade you
TRADE_S = 3.0
UNITS_PER_M = 100.0
MAX_MATCHES = 80
MIN_SPOT = 3                 # deaths at a callout before it's listed


def deaths(match, puuid: str, table=None, callout=None) -> list[dict]:
    """This player's deaths in one match with cost, nearest teammate, isolated, traded and where."""
    me = match.players.get(puuid)
    if me is None:
        return []
    cost = {(d["round"], d["t"]): d["cost"] for d in winprob.death_costs(match, puuid, table)}
    out = []
    for rnd in match.rounds:
        dead: set[str] = set()
        ks = sorted(rnd.kills, key=lambda k: k.t_round_ms)
        for i, k in enumerate(ks):
            if k.victim == puuid:
                mates = [pl for pl in k.player_locations
                         if pl.team == me.team and pl.puuid != puuid and pl.puuid not in dead]
                near = min((((pl.x - k.victim_x) ** 2 + (pl.y - k.victim_y) ** 2) ** 0.5 / UNITS_PER_M for pl in mates),
                           default=None)
                traded = any(k2.victim == k.killer and k2.killer_team == me.team
                             and 0 <= k2.t_round_ms - k.t_round_ms <= TRADE_S * 1000 for k2 in ks[i + 1:])
                where = ""
                if callout is not None:
                    try:
                        where = callout(k.victim_x, k.victim_y) or ""
                    except Exception:            # noqa: BLE001 (no map data: no callout)
                        where = ""
                out.append({"round": rnd.index + 1, "t": round(k.t_round_ms / 1000), "side": rnd.side_of(me.team),
                            "cost": round(cost.get((rnd.index + 1, k.t_round_ms), 0.0), 3),
                            "near": round(near, 1) if near is not None else None,
                            "isolated": near is None or near > TRADE_M, "traded": traded, "where": where,
                            "weapon": k.weapon, "won": rnd.winning_team == me.team})
            dead.add(k.victim)
    return out


def review(rows: list[dict], cache_dir: Path, puuid: str, load, callouts=None, links=None) -> dict:
    """rows newest first; callouts(map_id or name) -> (x, y) -> label or None; links(match_id) -> URL.
    -> {"items": costliest first, "n", "isolated", "traded", "cost_iso", "cost_rest", "spots": [...], "lines"}"""
    table = winprob.table(cache_dir)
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
            except Exception:                    # noqa: BLE001 (a broken cache file: skip it)
                return None, False
            if puuid not in m.players:
                return None, True
            co = callouts(m.map_id, m.map_name) if callouts else None
            return (m.map_name, deaths(m, puuid, table, co)), co is not None or not callouts
        got = permatch.cached("deaths", f, (puuid, (table or {}).get("at")), compute)   # 5.128
        if got is None:
            continue
        map_name, ds = got
        for d in ds:
            items.append({**d, "match_id": r["match_id"], "map": r.get("map") or map_name, "agent": r.get("agent", ""),
                          "date": str(r.get("started_at", ""))[:10], "url": links(r["match_id"]) if links else ""})
        n += 1
        if n >= MAX_MATCHES:
            break
    iso = [d for d in items if d["isolated"]]
    rest = [d for d in items if not d["isolated"]]
    avg = (lambda xs: sum(d["cost"] for d in xs) / len(xs) if xs else None)  # noqa: E731
    spots: dict[tuple, list] = defaultdict(list)
    for d in items:
        if d["where"]:
            spots[(d["map"], d["where"], d["side"])].append(d)
    spot_rows = sorted(({"map": k[0], "where": k[1], "side": k[2], "n": len(v),
                         "isolated": sum(1 for d in v if d["isolated"]), "cost": sum(d["cost"] for d in v)}
                        for k, v in spots.items() if len(v) >= MIN_SPOT), key=lambda s: -s["cost"])[:12]
    out = {"items": sorted(items, key=lambda d: -d["cost"]), "n": len(items), "matches": n,
           "isolated": len(iso), "traded": sum(1 for d in items if d["traded"]),
           "untraded_iso_cost": round(sum(d["cost"] for d in iso if not d["traded"]), 1),
           "cost_iso": avg(iso), "cost_rest": avg(rest), "spots": spot_rows, "lines": []}
    ref = lambda xs: [(d["match_id"], d["round"], d["map"]) for d in sorted(xs, key=lambda d: -d["cost"])]  # noqa: E731
    if items and len(iso) / len(items) >= 0.4:
        out["lines"].append(Tip(f"{len(iso)} of your {len(items)} deaths ({100 * len(iso) / len(items):.0f} %) were alone: no "
                            f"teammate within {TRADE_M:.0f} m. Those cost your team {out['untraded_iso_cost']} rounds "
                            "of win chance without a trade.", len(items), "deaths",
                                ref(d for d in iso if not d["traded"] and not d["won"])))
    if out["cost_iso"] and out["cost_rest"] and out["cost_iso"] > 1.3 * out["cost_rest"]:
        out["lines"].append(Tip(f"A death alone cost {out['cost_iso']:.0%} win chance on average, one near a teammate "
                            f"{out['cost_rest']:.0%}: play your fights where someone can trade.", len(items), "deaths"))
    for s in spot_rows[:2]:
        if s["isolated"] >= max(2, s["n"] // 2):
            out["lines"].append(Tip(f"{s['map']}, {s['where']} ({s['side']}): {s['n']} deaths, {s['isolated']} of them "
                                "alone. Go there with someone, or not first.", s["n"], "deaths",
                                    ref(spots[(s["map"], s["where"], s["side"])])))
    return out
