"""Match history -> one row per game for one player, stored in profiles/<id>/stats/games.json.

Two sources:
  * full matches (v4 history, 10 per request, cached forever): everything, incl. opening
    duels, where you died / got kills, trades, KAST and which agents both teams played.
  * HenrikDev's stored archive (v1, 20 summaries per request): map, agent, result, K/D/A and
    score only, but it goes much further back. Used where no full match is available.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from ..analysis.core import death_infos
from ..maps import MapInfo, MapRegistry
from ..models import Match
from ..parse import parse_match
from .. import timeline
from . import power, roles

QUEUES = ("competitive", "premier", "unrated")
ROW_VERSION = 14           # bump when rows from full matches gain fields; old rows are rebuilt from the cache
ISOLATED_UNITS = 2000      # ~20 m to the nearest living teammate
TRADE_MS = 3000
CARD_RE = __import__("re").compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")   # a player card id
Log = Callable[[str], None]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# rows
# ---------------------------------------------------------------------------
def _area(mi: MapInfo | None, x: float, y: float) -> str:
    if mi is None:
        return "?"
    try:
        return mi.area(x, y)
    except Exception:
        return "?"


def row_from_match(match: Match, puuid: str, mi: MapInfo | None) -> dict | None:
    me = match.players.get(puuid)
    if me is None or not match.rounds:
        return None
    team, opp = me.team, match.other_team(me.team)
    own_r, opp_r = match.team_rounds_won.get(team, 0), match.team_rounds_won.get(opp, 0)
    n = len(match.rounds)
    row = {
        "match_id": match.match_id, "started_at": match.started_at, "queue": (match.queue or "").lower(),
        "map": match.map_name, "agent": me.agent, "role": roles.role_of(me.agent),
        "won": 1.0 if own_r > opp_r else (0.0 if own_r < opp_r else 0.5), "score": f"{own_r}-{opp_r}",
        "rounds": n, "kills": me.kills, "deaths": me.deaths, "assists": me.assists,
        "acs": round(me.score / n, 1), "source": "full",
        "fk": 0, "fd": 0, "kast": 0, "adr": 0.0, "traded_deaths": 0,
        "sides": {"attack": [0, 0], "defense": [0, 0]},    # [rounds played, rounds won]
        "openings": [],      # [side, area, 1 = you got the first kill / 0 = you died first]
        "deaths_at": [],     # [side, area, traded 0/1, first death 0/1]
        "kills_at": [],      # [side, area]
        "v": ROW_VERSION,
        "trade_kills": 0,     # kills on someone who had just killed a teammate
        "op_rounds": 0, "op_kills": 0,
        "first_in": {"attack": 0, "defense": 0},     # rounds where your team's first fight involved you
        "survived": {"attack": 0, "defense": 0},
        "iso": {"attack": [0, 0, 0, 0], "defense": [0, 0, 0, 0]},   # [kills, far from team, deaths, far from team]
        "def_zones": [],      # where you were at your defense fights (A / B / C / Mid ...)
        "own_agents": sorted(p.agent for p in match.players_on(team)),
        "opp_agents": sorted(p.agent for p in match.players_on(opp)),
        # v3: aim and late-round numbers
        "shots": [me.headshots, me.bodyshots, me.legshots],
        "duels": [],          # [distance in m, 1 = you won the fight / 0 = you died]
        "clutch": {},         # "X" (1vX) -> [attempts, won]
        "retake": [0, 0],     # defense rounds they planted while you were alive: [rounds, won]
        "postplant": [0, 0],  # attack rounds your team planted while you were alive: [rounds, won]
        "tier": me.tier or "",   # v4: rank shown in the match (Progress › rank over time)
        # v10: the player card and account level in this match (Home's header shows the newest)
        "card": me.card if CARD_RE.fullmatch(me.card) else "", "level": me.level,
        # 4.15 (row v6): the patch, how strong both lobbies were (mean rank id, 3 = Iron 1 ... 27 = Radiant)
        "patch": patch_of(match.game_version),
        "own_tier": _mean_tier(match.players_on(team)), "opp_tier": _mean_tier(match.players_on(opp)),
        "no_util": [0, 0] if match.has_utility else None,   # [deaths in rounds you cast nothing, deaths]
        # v5: utility, economy per round, teammates, everyone's numbers by agent
        "casts": casts(me.ability_casts) if match.has_utility else None,
        "weapons": {},        # v12: weapon -> [rounds, won, kills, head, body, legs] (stats/weapons.py)
        "econ": [],           # per round: [round number, side, won, your loadout, team average, enemy average]
        "mates": [{"name": p.riot_id, "premade": bool(me.party_id) and p.party_id == me.party_id}
                  for p in match.players_on(team) if p.puuid != puuid],
    }
    dmg = 0
    for rnd in match.rounds:
        side = rnd.side_of(team)
        row["sides"][side][0] += 1
        if rnd.winning_team == team:
            row["sides"][side][1] += 1
        st = rnd.stats.get(puuid)
        if st:
            dmg += st.damage_dealt
        got_kill = assisted = died = traded = False
        if st and (st.weapon or "").lower() == "operator":
            row["op_rounds"] += 1
        if st and st.weapon:
            w = row["weapons"].setdefault(st.weapon, [0] * 6)
            for i, x in enumerate((1, int(rnd.winning_team == team), st.kills, st.headshots, st.bodyshots,
                                   st.legshots)):
                w[i] += x
        # first engagement of your team in this round: were you in it?
        first_team = next((k for k in rnd.kills if team in (k.killer_team, k.victim_team)), None)
        if first_team and puuid in (first_team.killer, first_team.victim):
            row["first_in"][side] += 1
        if rnd.kills:
            k0 = rnd.kills[0]
            if k0.killer == puuid:
                loc = k0.loc_of(puuid)
                row["fk"] += 1
                row["openings"].append([side, _area(mi, loc.x, loc.y) if loc else "?", 1])
            elif k0.victim == puuid:
                row["fd"] += 1
                row["openings"].append([side, _area(mi, k0.victim_x, k0.victim_y), 0])
        dead: set[str] = set()
        for i, k in enumerate(rnd.kills):
            if k.killer == puuid:
                got_kill = True
                loc = k.loc_of(puuid)
                row["kills_at"].append([side, _area(mi, loc.x, loc.y) if loc else "?"])
                if (k.weapon or "").lower() == "operator":
                    row["op_kills"] += 1
                # trade: the victim had killed one of your teammates just before
                if any(p.killer == k.victim and p.victim_team == team and p.victim != puuid
                       and 0 <= k.t_round_ms - p.t_round_ms <= TRADE_MS for p in rnd.kills[:i]):
                    row["trade_kills"] += 1
                if loc:
                    near = _nearest_mate(k, puuid, team, dead, loc.x, loc.y)
                    row["iso"][side][0] += 1
                    if near is None or near > ISOLATED_UNITS:
                        row["iso"][side][1] += 1
                    if side == "defense" and mi is not None:
                        row["def_zones"].append(_zone(mi, loc.x, loc.y))
            if k.victim == puuid:
                near = _nearest_mate(k, puuid, team, dead, k.victim_x, k.victim_y)
                row["iso"][side][2] += 1
                if near is None or near > ISOLATED_UNITS:
                    row["iso"][side][3] += 1
                if side == "defense" and mi is not None:
                    row["def_zones"].append(_zone(mi, k.victim_x, k.victim_y))
            if puuid in k.assistants:
                assisted = True
            dead.add(k.victim)
        _late_round(row, match, rnd, puuid, team, opp, side)
        row["econ"].append(_econ(rnd, puuid, team, opp, side))
        for di in death_infos(match, rnd, mi):
            if di.kill.victim == puuid:
                died = True
                traded = di.traded
                row["deaths_at"].append([side, _area(mi, di.kill.victim_x, di.kill.victim_y),
                                         int(di.traded), int(di.first_death)])
                row["traded_deaths"] += int(di.traded)
                break
        # 4.15: per round also your kills and whether you died (buy-adjusted numbers, evidence.py)
        row["econ"][-1] += [sum(1 for k in rnd.kills if k.killer == puuid), int(died)]
        if died and row["no_util"] is not None and st is not None:
            row["no_util"][1] += 1
            if not any(casts(st.ability_casts).values()):
                row["no_util"][0] += 1
        if got_kill or assisted or not died or traded:
            row["kast"] += 1
        if not died:
            row["survived"][side] += 1
    row["adr"] = round(dmg / n, 1)
    row["lobby"] = lobby_metrics(match)
    row["lobby_agents"] = lobby_agents(match, puuid)
    row["peers"] = peer_metrics(match, puuid)      # v7 (4.18): everyone else with rank, for "you vs your rank"
    row["power"] = power.match_score(timeline.of(match), puuid)   # v8: the match score (stats/power.py)
    row.update(match_tags(match, puuid, team))
    row.update(parties(match, puuid, team))
    return row


def _stacks(players: list) -> list[int]:
    """Party sizes of one team, biggest first: [2, 2, 1] is a duo, another duo and a solo player. A player without a
    party id counts as solo."""
    by: dict[str, int] = {}
    solo = 0
    for p in players:
        if p.party_id:
            by[p.party_id] = by.get(p.party_id, 0) + 1
        else:
            solo += 1
    return sorted([*by.values(), *[1] * solo], reverse=True)


def parties(match: Match, puuid: str, team: str) -> dict:
    """v13: who queued together, from HenrikDev's party ids: your party's size, and both teams' party sizes."""
    me = match.players.get(puuid)
    mine = [p for p in match.players.values() if p.team == team]
    theirs = [p for p in match.players.values() if p.team != team]
    size = sum(1 for p in mine if me and me.party_id and p.party_id == me.party_id) or 1
    return {"party": size, "our_stacks": _stacks(mine), "opp_stacks": _stacks(theirs)}


PARTY_NAMES = {1: "Solo", 2: "Duo", 3: "Trio", 4: "4-stack", 5: "5-stack"}


def party_name(n: int) -> str:
    return PARTY_NAMES.get(n, f"{n}-stack")


def stacks_text(stacks: list[int]) -> str:
    """[5] -> "5-stack", [2, 2, 1] -> "2+2+1", [1, 1, 1, 1, 1] -> "all solo"."""
    if not stacks:
        return ""
    if stacks[0] == 5:
        return "5-stack"
    if all(s == 1 for s in stacks):
        return "all solo"
    return "+".join(map(str, stacks))


def match_tags(match: Match, puuid: str, team: str) -> dict:
    """v11: MVP (2 = best combat score of the match, 1 = best of your team), aces (rounds with 5 kills) and
    flawless rounds (your team won without anyone on it dying)."""
    everyone = sorted(match.players.values(), key=lambda p: p.score, reverse=True)
    mine = [p for p in everyone if p.team == team]
    mvp = 2 if everyone and everyone[0].puuid == puuid else (1 if mine and mine[0].puuid == puuid else 0)
    aces = sum(1 for rnd in match.rounds if sum(1 for k in rnd.kills if k.killer == puuid) >= 5)
    flawless = sum(1 for rnd in match.rounds
                   if rnd.winning_team == team and not any(k.victim_team == team for k in rnd.kills))
    return {"mvp": mvp, "aces": aces, "flawless": flawless}


def lobby_rank(row: dict) -> str:
    """The average rank of everyone in the match (both teams' averages, rounded to a rank), or ""."""
    from .rank import tier_name
    ts = [t for t in (row.get("own_tier"), row.get("opp_tier")) if t]
    return tier_name(round(sum(ts) / len(ts))) if ts else ""


def tags(row: dict) -> list[str]:
    """The labels for a match history row, best first."""
    out = []
    if row.get("mvp") == 2:
        out.append("MVP")
    elif row.get("mvp") == 1:
        out.append("Team MVP")
    if row.get("aces"):
        out.append("Ace" if row["aces"] == 1 else f"{row['aces']} aces")
    won = [int(x) for x, (_, w) in (row.get("clutch") or {}).items() if w and str(x).isdigit() and int(x) >= 2]
    if won:
        out.append(f"1v{max(won)} clutch")
    if row.get("flawless"):
        out.append("Flawless" if row["flawless"] == 1 else f"{row['flawless']} flawless")
    return out


SLOTS = ("grenade", "ability1", "ability2", "ultimate")
PATCH_RE = __import__("re").compile(r"(\d{1,2})\.(\d{2})")


def patch_of(version: str) -> str:
    """"release-09.10-shipping-12-2843215" -> "9.10" ("" if unknown)."""
    m = PATCH_RE.search(version or "")
    return f"{int(m.group(1))}.{m.group(2)}" if m else ""


def _mean_tier(players) -> float | None:
    from .rank import tier_id
    ids = [t for t in (tier_id(p.tier) for p in players) if t and t >= 3]
    return round(sum(ids) / len(ids), 1) if ids else None


def casts(ac: dict) -> dict[str, int]:
    """Riot sends ability1 or ability_1: one name per slot."""
    out = {s: 0 for s in SLOTS}
    for k, v in (ac or {}).items():
        k = k.lower().replace("_", "")
        if k in out:
            out[k] += int(v or 0)
    return out


def _econ(rnd, puuid: str, team: str, opp: str, side: str) -> list:
    own = [s.loadout_value for s in rnd.stats.values() if s.team == team]
    them = [s.loadout_value for s in rnd.stats.values() if s.team == opp]
    me = rnd.stats.get(puuid)
    return [rnd.number, side, int(rnd.winning_team == team), me.loadout_value if me else 0,
            round(sum(own) / len(own)) if own else 0, round(sum(them) / len(them)) if them else 0]


def lobby_agents(match: Match, puuid: str) -> list[list]:
    """Everyone else in the match by agent: [agent, ACS, kills, deaths, assists, opening duels (per round),
    headshot share, grenade, ability1, ability2, ultimate casts (per round, None without utility data)]."""
    n = len(match.rounds) or 1
    openings: dict[str, int] = {}
    for rnd in match.rounds:
        if rnd.kills:
            for pu in (rnd.kills[0].killer, rnd.kills[0].victim):
                if pu:
                    openings[pu] = openings.get(pu, 0) + 1
    out = []
    for p in match.players.values():
        if p.puuid == puuid:
            continue
        shots = p.headshots + p.bodyshots + p.legshots
        c = casts(p.ability_casts) if match.has_utility else None
        out.append([p.agent, round(p.score / n, 1), round(p.kills / n, 3), round(p.deaths / n, 3), round(p.assists / n, 3),
                    round(openings.get(p.puuid, 0) / n, 3), round(p.headshots / shots, 3) if shots else None]
                   + ([round(c[s] / n, 3) for s in SLOTS] if c else [None] * 4))
    return out


def peer_metrics(match: Match, puuid: str) -> list[list]:
    """Everyone else in the match with a known rank: [rank id, ACS, kills, deaths, assists (per round), ADR,
    headshot share (None without shots), KAST share, first kills, first deaths, 0-100 score (v9, stats/power.py)]."""
    from .rank import tier_id
    n = len(match.rounds) or 1
    dmg: dict[str, int] = {}
    fk: dict[str, int] = {}
    fd: dict[str, int] = {}
    for rnd in match.rounds:
        for pu, st in rnd.stats.items():
            dmg[pu] = dmg.get(pu, 0) + (st.damage_dealt or 0)
        if rnd.kills:
            k0 = rnd.kills[0]
            if k0.killer:
                fk[k0.killer] = fk.get(k0.killer, 0) + 1
            if k0.victim:
                fd[k0.victim] = fd.get(k0.victim, 0) + 1
    kast = kast_rounds(match)
    tl = timeline.of(match)
    out = []
    for p in match.players.values():
        t = tier_id(p.tier)
        if p.puuid == puuid or t is None:
            continue
        shots = p.headshots + p.bodyshots + p.legshots
        out.append([t, round(p.score / n, 1), round(p.kills / n, 3), round(p.deaths / n, 3), round(p.assists / n, 3),
                    round(dmg.get(p.puuid, 0) / n, 1), round(p.headshots / shots, 3) if shots else None,
                    round(kast.get(p.puuid, 0) / n, 3), fk.get(p.puuid, 0), fd.get(p.puuid, 0),
                    power.points((power.match_score(tl, p.puuid) or {}).get("score"))])
    return out


def kast_rounds(match: Match) -> dict[str, int]:
    """puuid -> rounds with a Kill, an Assist, Survived or a Traded death (the killer died within TRADE_MS to the
    victim's team)."""
    kast: dict[str, int] = {}
    for rnd in match.rounds:
        good: set[str] = set()
        dead: set[str] = set()
        for i, k in enumerate(rnd.kills):
            if k.killer:
                good.add(k.killer)
            good.update(k.assistants or [])
            dead.add(k.victim)
            if any(k2.victim == k.killer and k2.killer_team == k.victim_team
                   and 0 <= k2.t_round_ms - k.t_round_ms <= TRADE_MS for k2 in rnd.kills[i + 1:]):
                good.add(k.victim)
        for p in match.players.values():
            if p.puuid in good or p.puuid not in dead:
                kast[p.puuid] = kast.get(p.puuid, 0) + 1
    return kast


def multi_kills(match: Match, least: int = 3) -> dict[str, int]:
    """puuid -> rounds in which the player got at least `least` kills (tracker.gg's "MK")."""
    out: dict[str, int] = {}
    for rnd in match.rounds:
        per: dict[str, int] = {}
        for k in rnd.kills:
            if k.killer and k.victim_team != k.killer_team:
                per[k.killer] = per.get(k.killer, 0) + 1
        for pu, c in per.items():
            if c >= least:
                out[pu] = out.get(pu, 0) + 1
    return out


def _late_round(row: dict, match: Match, rnd, puuid: str, team: str, opp: str, side: str) -> None:
    """Duel ranges, 1vX clutches, retakes and post-plants for one round."""
    won = rnd.winning_team == team
    for k in rnd.kills:
        if k.killer == puuid and k.victim:
            loc = k.loc_of(puuid)
            if loc:
                row["duels"].append([round(((loc.x - k.victim_x) ** 2 + (loc.y - k.victim_y) ** 2) ** 0.5 / 100), 1])
        elif k.victim == puuid and k.killer:
            loc = k.loc_of(k.killer)
            if loc:
                row["duels"].append([round(((loc.x - k.victim_x) ** 2 + (loc.y - k.victim_y) ** 2) ** 0.5 / 100), 0])
    alive = {team: {p.puuid for p in match.players_on(team)}, opp: {p.puuid for p in match.players_on(opp)}}
    my_death = None
    clutch = None
    for k in sorted(rnd.kills, key=lambda k: k.t_round_ms):
        for t in alive.values():
            t.discard(k.victim)
        if k.victim == puuid:
            my_death = k.t_round_ms
            break
        if clutch is None and alive[team] == {puuid} and alive[opp]:
            clutch = len(alive[opp])
    if clutch:
        c = row["clutch"].setdefault(str(clutch), [0, 0])
        c[0] += 1
        c[1] += int(won)
    if rnd.plant:
        alive_at_plant = my_death is None or my_death > rnd.plant.t_round_ms
        if alive_at_plant:
            key = "retake" if side == "defense" else "postplant"
            row[key][0] += 1
            row[key][1] += int(won)


def _zone(mi: MapInfo, x: float, y: float) -> str:
    try:
        return mi.zone(x, y)
    except Exception:
        return "?"


def _nearest_mate(k, puuid: str, team: str, dead: set[str], x: float, y: float) -> float | None:
    best = None
    for pl in k.player_locations:
        if pl.team == team and pl.puuid != puuid and pl.puuid not in dead and pl.puuid != k.victim:
            d = ((pl.x - x) ** 2 + (pl.y - y) ** 2) ** 0.5
            best = d if best is None else min(best, d)
    return best


def lobby_metrics(match: Match) -> list[list[float]]:
    """Per player of this match (all 10): [kills, assists, deaths, opening duels] per round.
    Lets your style be compared with the players at your level, not with fixed numbers."""
    n = len(match.rounds) or 1
    openings: dict[str, int] = {}
    for rnd in match.rounds:
        if rnd.kills:
            k0 = rnd.kills[0]
            for pu in (k0.killer, k0.victim):
                if pu:
                    openings[pu] = openings.get(pu, 0) + 1
    return [[round(p.kills / n, 3), round(p.assists / n, 3), round(p.deaths / n, 3),
             round(openings.get(p.puuid, 0) / n, 3)] for p in match.players.values()]


def _tier(v) -> str:
    from .rank import tier_id, tier_name
    if isinstance(v, dict):
        v = v.get("id", v.get("name"))
    return tier_name(tier_id(v)) or (str(v) if isinstance(v, str) else "")


def row_from_stored(item: dict) -> dict | None:
    meta, st, teams = item.get("meta", {}) or {}, item.get("stats", {}) or {}, item.get("teams", {}) or {}
    team = (st.get("team") or "").lower()
    own, opp = teams.get(team), teams.get("blue" if team == "red" else "red")
    if not meta.get("id") or not isinstance(own, int) or not isinstance(opp, int) or own + opp == 0:
        return None
    agent = (st.get("character") or {}).get("name", "?")
    n = own + opp
    return {
        "match_id": meta["id"], "started_at": meta.get("started_at", ""), "queue": (meta.get("mode") or "").lower(),
        "map": (meta.get("map") or {}).get("name", "?"), "agent": agent, "role": roles.role_of(agent),
        "won": 1.0 if own > opp else (0.0 if own < opp else 0.5), "score": f"{own}-{opp}", "rounds": n,
        "kills": int(st.get("kills", 0) or 0), "deaths": int(st.get("deaths", 0) or 0),
        "assists": int(st.get("assists", 0) or 0), "acs": round(int(st.get("score", 0) or 0) / n, 1),
        "adr": round(int((st.get("damage") or {}).get("made", 0) or 0) / n, 1), "source": "stored",
        "puuid": st.get("puuid", ""), "tier": _tier(st.get("tier")),
    }


# ---------------------------------------------------------------------------
# storage
# ---------------------------------------------------------------------------
_CACHE: dict = {}                  # path -> ((mtime_ns, size), parsed file)
_CACHE_LOCK = __import__("threading").Lock()


class GameStore:
    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self) -> dict:
        """The file, parsed once per change (pages read every player's games on every visit).
        Returns a fresh top-level dict and games dict, so callers can add or replace games freely."""
        try:
            st = self.path.stat()
        except OSError:
            return {"version": 1, "games": {}, "updated": "", "puuid": ""}
        sig = (st.st_mtime_ns, st.st_size)
        hit = _CACHE.get(self.path)
        if hit is None or hit[0] != sig:
            try:
                data = json.loads(self.path.read_text())
            except ValueError:
                return {"version": 1, "games": {}, "updated": "", "puuid": ""}
            with _CACHE_LOCK:
                if len(_CACHE) > 200:
                    _CACHE.clear()
                _CACHE[self.path] = (sig, data)
            hit = (sig, data)
        data = hit[1]
        return {**data, "games": dict(data.get("games") or {})}

    def signature(self) -> tuple:
        try:
            st = self.path.stat()
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return (0, 0)

    def save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        tmp.replace(self.path)

    def rows(self) -> list[dict]:
        return sorted(self.load()["games"].values(), key=lambda r: r.get("started_at", ""), reverse=True)


# ---------------------------------------------------------------------------
# import
# ---------------------------------------------------------------------------
def import_games(client, region: str, platform: str, name: str, tag: str, store: GameStore,
                 cache_dir: Path, log: Log = lambda m: None, full_limit: int = 60,
                 stored_limit: int = 300, queues: tuple[str, ...] = QUEUES) -> dict:
    """Fetch history for one player. Incremental: stops paging once a page has nothing new.
    Returns counts {"full": n_new_full, "stored": n_new_stored, "total": n_rows, "offline": ""}.

    5.106: when HenrikDev isn't answering (down, overloaded, rate limit used up), the import keeps what it has (rows
    rebuilt from the cache, pages loaded before) and returns "offline" with the reason instead of failing."""
    data = store.load()
    games: dict = data["games"]
    reg = MapRegistry(cache_dir)
    roles.load(cache_dir)
    map_cache: dict[str, MapInfo | None] = {}
    puuid = data.get("puuid", "")
    new_full = new_stored = 0

    def map_info(m: Match) -> MapInfo | None:
        if m.map_id not in map_cache:
            try:
                map_cache[m.map_id] = reg.get(m.map_id, m.map_name)
            except Exception:
                map_cache[m.map_id] = None
        return map_cache[m.map_id]

    # rows from an older version lack newer numbers: rebuild them from the cached match (no API call)
    cached = Path(cache_dir) / "matches"
    for mid, r in list(games.items()):
        if r.get("source") == "full" and r.get("v", 1) < ROW_VERSION and (cached / f"{mid}.json").exists():
            try:
                m = parse_match(json.loads((cached / f"{mid}.json").read_text()))
                me = m.find_player(name, tag) or (m.players.get(puuid) if puuid else None)
                if me is not None:
                    games[mid] = row_from_match(m, me.puuid, map_info(m)) or r
            except Exception:
                pass

    offline = ""
    for q in queues:
        start = 0
        while start < full_limit and not offline:
            log(f"· {q}: loading recent matches {start + 1}–{start + 10} ...")
            try:
                page = client.match_history(region, platform, name, tag, mode=q, size=10, start=start)
            except Exception as e:
                data.update(games=games, puuid=puuid)
                store.save(data)                     # what's rebuilt and loaded so far is kept either way
                if not henrik_down(e):
                    raise
                offline = str(e) or e.__class__.__name__
                log(f"  ! HenrikDev isn't answering ({offline}): keeping what's here")
                break
            if not page:
                break
            fresh = 0
            for raw in page:
                mid = (raw.get("metadata") or {}).get("match_id")
                if not mid or (games.get(mid) or {}).get("source") == "full":
                    continue
                try:
                    m = parse_match({"data": raw})
                    me = m.find_player(name, tag) or (m.players.get(puuid) if puuid else None)
                    if me is None:
                        continue
                    puuid = me.puuid
                    row = row_from_match(m, me.puuid, map_info(m))
                except Exception as e:          # one odd match must not stop the import
                    log(f"  ! skipped {mid}: {e}")
                    continue
                if row:
                    games[mid] = row
                    fresh += 1
            new_full += fresh
            log(f"· {q}: {start + len(page)} recent matches checked, {new_full} new with full data")
            start += len(page)
            if len(page) < 10 or fresh == 0:
                break
        page_no = 1
        while (page_no - 1) * 20 < stored_limit and not offline:
            try:
                items, results = client.stored_matches(region, name, tag, mode=q, page=page_no, size=20)
            except Exception as e:
                log(f"  ! stored archive: {e}")
                break
            if not items:
                break
            fresh = 0
            seen_before = 0          # archive rows from an earlier import: we've reached old ground
            for it in items:
                row = row_from_stored(it)
                if row is None:
                    continue
                if row["match_id"] in games:
                    seen_before += games[row["match_id"]].get("source") == "stored"
                    continue
                if not puuid and row.get("puuid"):
                    puuid = row["puuid"]
                games[row["match_id"]] = row
                fresh += 1
            new_stored += fresh
            total = int(results.get("total") or 0)
            log(f"· {q}: archive page {page_no}, {new_stored} older matches added")
            if (fresh == 0 and seen_before) or (total and page_no * 20 >= total) or len(items) < 20:
                break
            page_no += 1
        data.update(games=games, puuid=puuid, **({} if offline else {"updated": _now()}))
        store.save(data)
    return {"full": new_full, "stored": new_stored, "total": len(games), "offline": offline}


def henrik_down(e: Exception) -> bool:
    """5.106: an error that means HenrikDev (or Riot behind it) isn't answering right now, not a wrong Riot ID."""
    from ..henrik import HenrikError
    if not isinstance(e, HenrikError):
        return isinstance(e, (ConnectionError, TimeoutError))
    return e.status is None or e.status == 429 or e.status >= 500 or e.code == 24
