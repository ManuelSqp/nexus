"""Win chance per moment (5.114): how likely a team is to win the round, right now.

The state of a round from one team's view: its side (attack/defense), players alive on each side and whether the
spike is down. Every round in the server's match cache (all players' games, both teams' views) counts: after
each kill and at the plant, the state is noted together with how the round ended. The chance of a state is its
share of won rounds, steadied toward a simple formula (more players alive is better, the spike helps the attack)
with PRIOR rounds' worth, so a state seen only a few times isn't taken at face value.

From that, every kill and plant has a value: how much it changed the killer's team's chance (WPA, "win
probability added"). A player's **impact** in a match is what their kills and plants added minus what their
deaths cost, in rounds: +1.5 means their moments were worth one and a half rounds to the team.

The table is learned in the background (once a day, new matches only) into data/cache/winprob.json; until then
the formula alone answers.
"""
from __future__ import annotations

import json
import math
import os
import threading
import time
from pathlib import Path

from ..models import Match

PRIOR = 12.0               # rounds' worth of the formula in every state
REBUILD_S = 24 * 3600
FILE = "winprob.json"
VERSION = 1
_lock = threading.Lock()
_table: dict | None = None
_table_at = 0.0


def key(side: str, us: int, them: int, planted: bool) -> str:
    return f"{side[0]}{us}{them}{'p' if planted else ''}"


def formula(side: str, us: int, them: int, planted: bool) -> float:
    """The prior: more players alive wins, the spike down helps the attackers, attack is slightly harder."""
    if us <= 0:
        return 0.0 if not (planted and side == "attack") else 0.12   # a planted spike can still go off
    if them <= 0:
        return 1.0 if not (planted and side == "defense") else 0.75   # a defuse is still needed
    x = 0.62 * (us - them) - 0.12
    if planted:
        x += 0.85 if side == "attack" else -0.85
    elif side == "defense":
        x += 0.18
    return 1 / (1 + math.exp(-x))


def states(match: Match):
    """For every round and team: [(state key, won)], one per moment (round start, after each kill, the plant)."""
    for rnd in match.rounds:
        for team in match.teams:
            opp = next((t for t in match.teams if t != team), "")
            side = rnd.side_of(team)
            won = rnd.winning_team == team
            us, them = len(match.players_on(team)), len(match.players_on(opp))
            planted = False
            plant_t = rnd.plant.t_round_ms if rnd.plant else None
            out = [(key(side, us, them, planted), won)]
            for k in sorted(rnd.kills, key=lambda k: k.t_round_ms):
                if plant_t is not None and not planted and k.t_round_ms > plant_t:
                    planted = True
                    out.append((key(side, us, them, planted), won))
                if k.victim_team == team:
                    us -= 1
                elif k.victim_team == opp:
                    them -= 1
                if us >= 0 and them >= 0:
                    out.append((key(side, max(us, 0), max(them, 0), planted), won))
            if plant_t is not None and not planted:
                out.append((key(side, us, them, True), won))
            yield from out


def learn(cache_dir: Path, load, have: dict | None = None) -> dict:
    """Count states over the cached matches not counted yet. have: the stored table (counts and match ids)."""
    t = have if have and have.get("v") == VERSION else {"v": VERSION, "counts": {}, "ids": []}
    seen = set(t["ids"])
    counts = t["counts"]
    for f in sorted((Path(cache_dir) / "matches").glob("*.json")):
        if f.stem in seen:
            continue
        try:
            m = load(f)
        except Exception:                          # noqa: BLE001 (a broken cache file: skip it)
            seen.add(f.stem)
            continue
        if len(m.teams) != 2 or not m.rounds:
            seen.add(f.stem)
            continue
        for k, won in states(m):
            c = counts.setdefault(k, [0, 0])
            c[0] += 1
            c[1] += 1 if won else 0
        seen.add(f.stem)
    t["ids"] = sorted(seen)
    t["at"] = time.time()
    return t


def chance(side: str, us: int, them: int, planted: bool, table: dict | None = None) -> float:
    p0 = formula(side, us, them, planted)
    if us <= 0 or them <= 0:
        return p0
    c = ((table or {}).get("counts") or {}).get(key(side, us, them, planted))
    if not c:
        return p0
    n, w = c
    return (w + PRIOR * p0) / (n + PRIOR)


def moments(match: Match, table: dict | None = None) -> list[dict]:
    """Every kill and plant with what it was worth: {round, t, kind, actor, target, team, before, after, delta}
    (chances of the actor's team, delta = after - before, so a kill is positive for the killer's team)."""
    out = []
    for rnd in match.rounds:
        alive = {t: len(match.players_on(t)) for t in match.teams}
        planted = False
        plant_t = rnd.plant.t_round_ms if rnd.plant else None

        def p(team):
            opp = next((t for t in match.teams if t != team), "")
            return chance(rnd.side_of(team), alive[team], alive.get(opp, 0), planted, table)
        events = [("kill", k.t_round_ms, k) for k in rnd.kills]
        if plant_t is not None:
            events.append(("plant", plant_t, rnd.plant))
        for kind, t, e in sorted(events, key=lambda x: (x[1], x[0] != "plant")):
            if kind == "plant":
                team = e.team or rnd.attacking_team
                before = p(team)
                planted = True
                out.append({"round": rnd.index + 1, "t": t, "kind": "plant", "actor": e.player, "target": "",
                            "team": team, "before": before, "after": p(team), "delta": p(team) - before})
                continue
            team = e.killer_team if e.killer and e.killer_team != e.victim_team else next(
                (x for x in match.teams if x != e.victim_team), "")
            before = p(team) if team else 0.5
            if e.victim_team in alive:
                alive[e.victim_team] -= 1
            after = p(team) if team else 0.5
            out.append({"round": rnd.index + 1, "t": t, "kind": "kill", "actor": e.killer, "target": e.victim,
                        "team": team, "before": before, "after": after, "delta": after - before})
    return out


def impact(match: Match, table: dict | None = None) -> dict[str, float]:
    """puuid -> rounds' worth of win chance: what their kills and plants added minus what their deaths cost."""
    out = {p: 0.0 for p in match.players}
    for m in moments(match, table):
        if m["actor"] in out:
            out[m["actor"]] += m["delta"]
        if m["kind"] == "kill" and m["target"] in out:
            out[m["target"]] -= m["delta"]
    return {p: round(v, 2) for p, v in out.items()}


def death_costs(match: Match, puuid: str, table: dict | None = None) -> list[dict]:
    """This player's deaths with what each cost the team (win chance lost), costliest first."""
    out = [dict(m, cost=m["delta"]) for m in moments(match, table) if m["kind"] == "kill" and m["target"] == puuid]
    return sorted(out, key=lambda m: -m["cost"])


def plays(match: Match, puuid: str, table: dict | None = None) -> list[dict]:
    """This player's kills and plants with what each added, best first."""
    return sorted((m for m in moments(match, table) if m["actor"] == puuid), key=lambda m: -m["delta"])


# ---------------------------------------------------------------------------- the stored table
def path(cache_dir: Path) -> Path:
    return Path(cache_dir) / FILE


def table(cache_dir: Path | None = None) -> dict | None:
    """The learned table (kept in memory; read from disk once), or None before the first learning."""
    global _table, _table_at
    if _table is not None or cache_dir is None:
        return _table
    try:
        _table = json.loads(path(cache_dir).read_text())
        _table_at = _table.get("at", 0)
    except (OSError, ValueError):
        _table = None
    return _table


def refresh(cache_dir: Path, load, force: bool = False) -> dict | None:
    """Learn from the matches not counted yet (at most once a day unless force) and store it."""
    global _table, _table_at
    if not _lock.acquire(blocking=False):
        return _table
    try:
        cur = table(cache_dir)
        if cur and not force and time.time() - cur.get("at", 0) < REBUILD_S:
            return cur
        t = learn(cache_dir, load, cur)
        tmp = path(cache_dir).with_suffix(".tmp")
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(t))
        os.replace(tmp, path(cache_dir))
        _table, _table_at = t, t["at"]
        return t
    finally:
        _lock.release()


def rounds_learned(t: dict | None) -> int:
    """How many round starts the table counted (each round twice, once per team)."""
    if not t:
        return 0
    return sum(c[0] for k, c in t.get("counts", {}).items() if k[1:3] == "55" and not k.endswith("p")) // 2
