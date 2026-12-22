"""5.138.0: a 10-minute warm-up from the mistakes of the last day you played.

Every duel of that day (your kills and your deaths to a gun) with its distance, whether it was the round's first one
and whether you had just killed somebody. A topic counts as a mistake when you lost at least half of at least
MIN_DUELS such duels; headshots when you were clearly under your own usual rate. The warm-up trains the up to three
topics that cost the most, in the aim trainer's scenarios that are closest to them."""
from __future__ import annotations

from pathlib import Path

from . import permatch
from . import progress as pg
from . import smartsession as sm
from . import trainer as tr
from .sessions import play_day

CLOSE, FAR = 10.0, 25.0      # metres
AFTER_KILL_MS = 4000
MIN_DUELS = 3
GUNLESS = {"", "Melee", "Tactical Knife"}
TOPICS = {                   # -> the scenarios, first the ones closest to it
    "close": ("flick_close", "track_close", "onetap_close"),
    "far": ("flick_far", "onetap_far", "flick_tiny"),
    "first": ("peek_fast", "angle_wide", "reflex_head"),
    "next": ("tswitch", "burst", "wide_three"),
    "heads": ("onetap_heads", "onetap_multi", "onetap_peek"),
}


def duels(match, puuid: str) -> list[dict]:
    """[{won, m (metres or None), first, after}] of one match."""
    me = match.players.get(puuid)
    if me is None:
        return []
    out = []
    for rnd in match.rounds:
        ks = sorted(rnd.kills, key=lambda k: k.t_round_ms)
        last = None
        for i, k in enumerate(ks):
            if puuid not in (k.killer, k.victim) or not k.killer or k.killer_team == k.victim_team:
                continue
            if (k.weapon or "") in GUNLESS or (k.weapon_type and k.weapon_type.lower() not in ("weapon", "gun")):
                continue                                 # an ability, the spike, a knife: nothing to aim
            other = k.loc_of(k.killer)
            m = (((other.x - k.victim_x) ** 2 + (other.y - k.victim_y) ** 2) ** 0.5 / 100) if other else None
            won = k.killer == puuid
            out.append({"won": won, "m": m, "first": i == 0, "after": last is not None and k.t_round_ms - last <= AFTER_KILL_MS})
            if won:
                last = k.t_round_ms
    return out


def analyse(rows: list[dict], cache_dir: Path, puuid: str, load) -> dict | None:
    """The last day with matches: {day, games, duels, topics: [{id, lost, n, text}]}, the costliest first."""
    days = [(d, r) for r in rows if (d := play_day(r)) and r.get("source") == "full"]
    if not days:
        return None
    day = max(d for d, _ in days)
    mine = [r for d, r in days if d == day]
    all_d: list[dict] = []
    for r in mine:
        f = Path(cache_dir) / "matches" / f"{r.get('match_id')}.json"
        if not r.get("match_id") or not f.is_file():
            continue

        def compute(f=f):
            try:
                return duels(load(f), puuid), True
            except Exception:                            # noqa: BLE001 (a broken cache file: skip it)
                return [], False
        all_d += permatch.cached("duels", f, puuid, compute)
    pools = {"close": ([d for d in all_d if d["m"] is not None and d["m"] < CLOSE], f"duels under {CLOSE:.0f} m"),
             "far": ([d for d in all_d if d["m"] is not None and d["m"] > FAR], f"duels over {FAR:.0f} m"),
             "first": ([d for d in all_d if d["first"]], "first duels of a round"),
             "next": ([d for d in all_d if d["after"]], "duels right after a kill")}
    topics = []
    for k, (ds, name) in pools.items():
        lost = sum(1 for d in ds if not d["won"])
        if len(ds) >= MIN_DUELS and lost * 2 >= len(ds):
            topics.append({"id": k, "lost": lost, "n": len(ds), "text": f"You lost {lost} of {len(ds)} {name}."})
    hs, usual = pg.value(mine, "hs"), pg.value([r for _, r in days if _ != day][-60:], "hs")
    if hs is not None and usual is not None and hs < usual * 0.85:
        topics.append({"id": "heads", "lost": 3, "n": 0, "text": f"Headshots: {hs:.0%}, usually {usual:.0%}."})
    topics.sort(key=lambda t: -t["lost"])
    return {"day": day, "games": len(mine), "duels": len(all_d), "topics": topics[:3]}


def plan(a: dict | None, runs: list[dict], goal: str = "normal") -> dict | None:
    """About 10 minutes: two easy rounds, then the topics in turns, at your level. None without a mistake to train."""
    if not a or not a["topics"]:
        return None
    g = sm.GOALS.get(goal, sm.GOALS["normal"])
    rounds = 11
    each = -(-rounds // len(a["topics"]))
    last = {r["s"]: r.get("t", 0) for r in runs}
    seqs = []
    for t in a["topics"]:
        ids = sorted(TOPICS[t["id"]][:3 if len(a["topics"]) == 1 else 2], key=lambda s: last.get(s, 0))
        seqs.append([(ids[i % len(ids)], t) for i in range(each)])
    order = [x for group in zip(*seqs) for x in group][:rounds]
    items = [{"id": s, "name": tr.SCENARIOS[s]["name"], "seconds": 30, "why": "warm-up"} for s in ("grid_speed", "track_smooth")]
    items += [{"id": s, "name": tr.SCENARIOS[s]["name"], "seconds": sm.ROUND_S, "why": t["text"], "k": sm.start_k(runs, s, g)}
              for s, t in order]
    return {"kind": "warmup", "leveled": True, "name": "Warm-up from your last matches", "minutes": 10, "items": items, "goal": g,
            "adaptive": True}
