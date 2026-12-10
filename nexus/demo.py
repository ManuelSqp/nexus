"""5.72: a demo team with sample data (Settings › Demo), to show Nexus to a new team without anyone's real games.
Five made-up players (tag DEMO) with 30 days of believable games, a team with roles and a map pool, strats, lineups,
an event, check-ins. Everything is marked, and "Remove the demo" deletes all of it. The numbers are random: nothing
here is a real player."""
from __future__ import annotations

import json
import random
import time
from datetime import datetime, timedelta, timezone

from .stats.games import ROW_VERSION
from . import atomic

PLAYERS = [("Ace", "Duelist", ["Jett", "Raze"], "Entry"), ("Smokes", "Controller", ["Omen", "Clove"], "Controller"),
           ("Recon", "Initiator", ["Sova", "Fade"], "Initiator"), ("Anchor", "Sentinel", ["Killjoy", "Cypher"], "Anchor"),
           ("Flex", "Initiator", ["Skye", "Breach"], "Flex")]
MAPS = ["Ascent", "Bind", "Haven", "Lotus", "Sunset"]
SITES = ["A", "B"]
TAG = "DEMO"


def rows_for(style: str, agents: list[str], rnd: random.Random, days: int = 30, now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    out = []
    for i in range(days):
        if rnd.random() < 0.35:
            continue
        for k in range(rnd.randint(1, 3)):
            d = now - timedelta(days=i, hours=rnd.randint(0, 3), minutes=40 * k)
            won = rnd.random() < 0.52
            us, them = (13, rnd.randint(5, 11)) if won else (rnd.randint(5, 11), 13)
            rounds = us + them
            entry = style == "Entry"
            kills = max(3, int(rnd.gauss(17 if entry else 14, 4)))
            deaths = max(4, int(rnd.gauss(15, 3)))
            out.append({
                "match_id": f"demo-{d.strftime('%Y%m%d')}-{k}", "started_at": d.replace(microsecond=0).isoformat(),
                "queue": "competitive", "map": MAPS[(i + k) % len(MAPS)], "agent": rnd.choice(agents), "won": 1.0 if won else 0.0,
                "score": f"{us}-{them}", "rounds": rounds, "kills": kills, "deaths": deaths, "assists": rnd.randint(2, 9),
                "acs": round(rnd.gauss(235 if entry else 195, 30), 1), "source": "full", "v": ROW_VERSION,
                "fk": rnd.randint(2, 6) if entry else rnd.randint(0, 3), "fd": rnd.randint(2, 5) if entry else rnd.randint(0, 3),
                "kast": rnd.randint(13, 19), "adr": round(rnd.gauss(140, 20), 1), "traded_deaths": rnd.randint(1, 5),
                "sides": {"attack": [12, rnd.randint(4, 9)], "defense": [rounds - 12, rnd.randint(4, 9)]},
                "openings": [["attack", rnd.choice(SITES), rnd.randint(0, 1)] for _ in range(rnd.randint(1, 4))],
                "deaths_at": [], "kills_at": [], "trade_kills": rnd.randint(1, 5), "op_rounds": 0, "op_kills": 0,
                "first_in": {"attack": rnd.randint(4, 7) if entry else rnd.randint(0, 2), "defense": rnd.randint(1, 3)},
                "survived": {"attack": rnd.randint(2, 5), "defense": rnd.randint(2, 8 if style == "Anchor" else 4)},
                "iso": {"attack": [10, rnd.randint(1, 6), 8, rnd.randint(1, 5)], "defense": [8, 1, 7, 1]},
                "def_zones": [rnd.choice(SITES) for _ in range(6)], "own_agents": [], "opp_agents": [],
                "shots": [rnd.randint(8, 14), rnd.randint(35, 50), rnd.randint(3, 8)], "duels": [], "clutch": {},
                "retake": [0, 0], "postplant": [0, 0], "tier": "", "patch": "", "own_tier": 0, "opp_tier": 0,
                "no_util": None, "casts": None, "econ": [], "mates": [], "demo": True})
    return out


STRATS = [("Ascent", "attack", "A split", [("Setup", "Smokes heaven and tree, Sova dart A main"), ("Go", "Jett dash site, trade fast")]),
          ("Bind", "defense", "B stack", [("Hold", "Killjoy util hookah, Omen smoke long"), ("Retake", "Wait for the flash, then go together")]),
          ("Haven", "attack", "C long default", [("Default", "Spread, info on garage"), ("Hit", "Late C hit with everything")])]


def create(store, sr, uid: int, seed: int | None = None) -> int:
    """Makes the demo team for this admin; returns its id."""
    rnd = random.Random(seed)
    pids, members = [], []
    for name, cls, agents, role in PLAYERS:
        pid = store.create_profile(uid, f"Demo {name}", TAG)
        pids.append(pid)
        p = sr.games(pid).path
        p.parent.mkdir(parents=True, exist_ok=True)
        rows = rows_for(role, agents, rnd)
        atomic.write_json(p, {"version": 1, "games": {r["match_id"]: r for r in rows}, "updated": "", "puuid": ""})
        members.append({"pid": pid, "kind": "starter", "roles": [role]})
    tid = store.create_team(uid, "Demo team")
    day = (datetime.now() + timedelta(days=2)).date().isoformat()
    store.update_team(tid, members=members, maps=MAPS,
                      sync={"demo": True, "events": [{"id": "d1e0", "date": day, "time": "19:30", "kind": "scrim",
                                                      "title": "vs Sample Squad", "map": "", "minutes": 120, "by": uid}]})
    for mp, side, name, steps in STRATS:
        store.create_strat(tid, uid, mp, side, name, {"steps": [{"name": a, "call": b, "items": []} for a, b in steps]})
    store.add_lineup(tid, uid, map="Ascent", agent="Sova", ability="Recon Bolt", side="attack", site="A", title="Dart A main from spawn")
    store.add_lineup(tid, uid, map="Bind", agent="Viper", ability="Toxic Screen", side="attack", site="B", title="Wall B long")
    ck = {f"demo-{(datetime.now() - timedelta(days=d)).strftime('%Y%m%d')}-0": {
        str(pid): {"caller": pids[0], "comms": rnd.randint(3, 5), "mood": rnd.randint(2, 5), "note": "", "habit": "", "at": time.time() - d * 86400}
        for pid in pids} for d in (1, 4, 8, 12)}
    td = sr.team_dir(tid)
    td.mkdir(parents=True, exist_ok=True)
    atomic.write_json(td / "checkins.json", ck)
    store.set("demo", json.dumps({"tid": tid, "pids": pids, "by": uid}))
    return tid


def remove(store) -> bool:
    try:
        d = json.loads(store.get("demo") or "{}")
    except ValueError:
        d = {}
    if not d.get("tid"):
        return False
    t = store.team(int(d["tid"]))
    if t is not None and t.sync_info.get("demo"):
        store.delete_team(t.id)
    for pid in d.get("pids") or []:
        p = store.profile(int(pid))
        if p is not None and p.tag == TAG:
            store.delete_profile(p.id)
    store.set("demo", "")
    return True
