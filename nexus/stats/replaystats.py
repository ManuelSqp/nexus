"""What the replay files show about each player (4.15): positions of all ten players, not just kill moments.

The match data only has everyone's position at the moment of a kill. A replay file (nexus/replayfile.py) has
every player twice a second for the whole round, so these numbers become measurable:

- **untradeable deaths**: when you died, no living teammate was within TRADE_M metres, and none got there in
  the next TRADE_S seconds. Nobody could have traded you, whatever they did.
- **retake arrival**: in defense rounds where the enemy planted while you were alive, how many seconds until
  you were within RETAKE_M metres of the spike (or "didn't get there").
- **setups**: where you stood SETUP_S seconds into the round (zone and callout), per map and side, and how
  many of those rounds your team won. The default you play, and which spot loses.
- **utility timing** (4.16, from the ability casts in the replay): in how many of your first fights of a round
  you had used an ability before, how often you died without using one, and when your first ability of the
  round comes (median, per side). Replays stored before 4.16 are read again once (needs the .vrf and vrfkit).

- **caught looking away** (5.124, from the direction everyone faces): in each gunfight death (the killer aimed at
  you, so not an ability or a wallbang), how far your view was from where the killer was. More than LOOK_AWAY
  degrees: he wasn't on your screen. Per map: where you stood, where he came from and what you were watching then,
  so the angles you keep leaving open show up.

- **what each ability is worth** (5.130, from the ability casts and their keys): after every cast in the round
  (not in the buy phase), did your team get a kill within FOLLOW_S seconds, or did you die in that time without
  one? Per agent and key (C, Q, E, X), against everyone on the server who played that agent.

Each match is worked out once for all ten players and kept next to the replay as <match id>.metrics.json.
"""
from __future__ import annotations

import json
import logging
import math
from collections import defaultdict
from pathlib import Path

from .. import replayfile
from ..maps import MapRegistry
from ..parse import parse_match
from .. import atomic

VERSION = 5                 # 3 (5.124): + looks; 4 (5.130): + abilities; 5 (5.139.0): + ultimates and orbs
UNITS_PER_M = 100.0
TRADE_M = 15.0
TRADE_S = 3.0
RETAKE_M = 12.0
SETUP_S = 20.0
FOLLOW_S = 4.0             # a kill by your team this soon after a cast counts as the cast's
AIMED = 25.0               # the killer's view within this of you: a gunfight (else an ability, a molly, a wallbang)
LOOK_AWAY = 60.0           # your view further than this from the killer: he wasn't on your screen
WATCH_M = 10.0             # "watching": the callout this far ahead of you
BEFORE_MS = 150            # your view just before the shot, not while already turning
log_ = logging.getLogger(__name__)


def _dist(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1]) / UNITS_PER_M


def _at(seq: list, t: float):
    return replayfile._at(seq, t)


def match_metrics(match, paths: dict[int, dict[str, list]], mi, casts: dict | None = None) -> dict[str, dict]:
    """puuid -> {deaths, untradeable, retakes: [seconds or None], setups: [[side, zone, area, won]],
    util: {fights, util_first, deaths, dry_deaths, first_cast: [[side, s]]} or None without cast data}."""
    have_casts = bool(casts)
    out: dict[str, dict] = {p: {"deaths": 0, "untradeable": 0, "retakes": [], "setups": [],
                                "util": {"fights": 0, "util_first": 0, "deaths": 0, "dry_deaths": 0, "first_cast": []}
                                if have_casts else None} for p in match.players}
    for r in match.rounds:
        if have_casts:
            _utility(match, r, (casts or {}).get(r.index) or {}, out)
        ps = paths.get(r.index)
        if not ps:
            continue
        for k in r.kills:
            me = k.victim
            if me not in ps or me not in out:
                continue
            t = k.t_round_ms / 1000
            team = match.team_of(me)
            spot = (k.victim_x, k.victim_y)
            mates = [p for p in ps if p != me and match.team_of(p) == team]
            near = False
            for dt in (0.0, 1.0, 2.0, TRADE_S):
                for m in mates:
                    pt = _at(ps[m], t + dt)
                    if pt is not None and _dist(pt, spot) <= TRADE_M:
                        near = True
                        break
                if near:
                    break
            out[me]["deaths"] += 1
            out[me]["untradeable"] += int(not near)
        # setups: where everyone stood SETUP_S into the round (before a plant)
        if mi is not None and (r.plant is None or r.plant.t_round_ms / 1000 > SETUP_S):
            for p, seq in ps.items():
                if p not in out:
                    continue
                pt = _at(seq, SETUP_S)
                if pt is None:
                    continue
                team = match.team_of(p)
                try:
                    zone, area = mi.zone(*pt), mi.area(*pt)
                except Exception:
                    continue
                out[p]["setups"].append([r.side_of(team), zone, area, int(r.winning_team == team)])
        # retakes: defenders alive at the plant, seconds until they reached the spike
        if r.plant is not None:
            tp = r.plant.t_round_ms / 1000
            spike = (r.plant.x, r.plant.y)
            for p, seq in ps.items():
                if p not in out or match.team_of(p) == r.plant.team or match.team_of(p) == "":
                    continue
                if not seq or seq[-1][0] < tp:          # dead before the plant
                    continue
                got = None
                for ts, x, y in seq:
                    if ts >= tp and _dist((x, y), spike) <= RETAKE_M:
                        got = round(ts - tp, 1)
                        break
                out[p]["retakes"].append(got)
    return out


def _utility(match, r, rc: dict[str, list[float]], out: dict) -> None:
    """One round: first fight with / without an ability before it, deaths without any, first cast time."""
    first: dict[str, float] = {}
    died: dict[str, float] = {}
    for k in r.kills:
        t = k.t_round_ms / 1000
        for p in (k.killer, k.victim):
            if p in out and p not in first:
                first[p] = t
        if k.victim in out:
            died.setdefault(k.victim, t)
    for p, o in out.items():
        u = o["util"]
        ts = sorted(rc.get(p) or [])
        if p in first:
            u["fights"] += 1
            u["util_first"] += int(any(t <= first[p] for t in ts))
        if p in died:
            u["deaths"] += 1
            u["dry_deaths"] += int(not any(t <= died[p] for t in ts))
        if ts:
            u["first_cast"].append([r.side_of(match.team_of(p)), ts[0]])


def _turn(a: float, b: float) -> float:
    """Smallest angle between two directions (degrees)."""
    return abs((a - b + 180) % 360 - 180)


def _bearing(frm, to) -> float:
    """World direction (degrees) from one point to another, in the replay's yaw convention."""
    return math.degrees(math.atan2(to[1] - frm[1], to[0] - frm[0])) % 360


def _pose(seq: list, times: list, ms: float):
    """[t, x, y, z, yaw] just before ms (within 0.3 s), or None."""
    import bisect
    i = bisect.bisect_right(times, ms) - 1
    if i < 0 or ms - seq[i][0] > 300 or len(seq[i]) < 5:
        return None
    return seq[i]


def looks(match, data: dict, offsets: dict[int, int], mi) -> dict[str, list]:
    """puuid -> [[side, where, from, watching, off_deg, caught]] for each gunfight death (5.124)."""
    known = {p.lower(): p for p in match.players}
    pos = {known[s.lower()]: v for s, v in (data.get("pos") or {}).items() if s.lower() in known}
    times = {p: [x[0] for x in v] for p, v in pos.items()}
    out: dict[str, list] = defaultdict(list)

    def name(x, y):
        try:
            return mi.area(x, y) if mi is not None else ""
        except Exception:
            return ""
    for r in match.rounds:
        off = offsets.get(r.index)
        if off is None:
            continue
        for k in r.kills:
            if not k.killer or k.killer == k.victim or k.killer not in pos or k.victim not in pos:
                continue
            ms = off + k.t_round_ms
            kp, vp = _pose(pos[k.killer], times[k.killer], ms), _pose(pos[k.victim], times[k.victim], ms - BEFORE_MS)
            if kp is None or vp is None:
                continue
            if _turn(kp[4], _bearing(kp[1:3], vp[1:3])) > AIMED:
                continue                                    # not a gunfight
            off_deg = _turn(vp[4], _bearing(vp[1:3], kp[1:3]))
            rad = math.radians(vp[4])
            ahead = (vp[1] + math.cos(rad) * WATCH_M * UNITS_PER_M, vp[2] + math.sin(rad) * WATCH_M * UNITS_PER_M)
            team = match.team_of(k.victim)
            out[k.victim].append([r.side_of(team), name(vp[1], vp[2]), name(kp[1], kp[2]), name(*ahead),
                                  round(off_deg), int(off_deg > LOOK_AWAY)])
    return dict(out)


def abilities(match, slots: dict[int, dict[str, list]]) -> dict[str, dict]:
    """puuid -> {"agent", "keys": {key: [casts, a kill by the team followed, you died without one]}} (5.130)."""
    out: dict[str, dict] = {}
    for r in match.rounds:
        rc = slots.get(r.index) or {}
        kills = [(k.t_round_ms / 1000, match.team_of(k.killer), k.victim) for k in r.kills if k.killer and k.killer != k.victim]
        deaths = {k.victim: k.t_round_ms / 1000 for k in r.kills}
        for p, casts in rc.items():
            team = match.team_of(p)
            o = out.setdefault(p, {"agent": match.players[p].agent, "keys": {}})
            for t, key in casts:
                if t < 0:
                    continue                                    # buy phase
                c = o["keys"].setdefault(key, [0, 0, 0])
                c[0] += 1
                followed = any(t < kt <= t + FOLLOW_S and kteam == team and match.team_of(v) != team for kt, kteam, v in kills)
                c[1] += int(followed)
                c[2] += int(not followed and p in deaths and t < deaths[p] <= t + FOLLOW_S)
    return out


def metrics_file(replays_dir: Path, match_id: str) -> Path:
    return replayfile._inside(Path(replays_dir), match_id, ".metrics.json")


def for_match(replays_dir: Path, cache_dir: Path, match_id: str, registry: MapRegistry | None = None) -> dict | None:
    """The metrics of one match (computed once, then read from <match id>.metrics.json), or None if the match
    has no replay file, isn't cached, or the replay doesn't line up."""
    try:
        f = metrics_file(replays_dir, match_id)
    except replayfile.ReplayError:
        return None
    if f.exists():
        try:
            src = replayfile.data_file(Path(replays_dir), match_id)
            fresh = not src.exists() or f.stat().st_mtime >= src.stat().st_mtime   # 4.43: the replay was read again
            d = json.loads(f.read_text())
            if d.get("v") == VERSION and fresh:
                return d
        except (OSError, ValueError):
            pass
    if not replayfile.has_replay(Path(replays_dir), match_id):
        return None
    cached = Path(cache_dir) / "matches" / f"{match_id}.json"
    if not cached.exists():
        return None
    try:
        match = parse_match(json.loads(cached.read_text()))
        data = replayfile.load(Path(replays_dir), match_id)
        if not data:
            return None
        if "casts" not in data:                 # stored before 4.16: read the .vrf again once for the casts
            data = _reread(Path(replays_dir), match_id) or data
        offsets, q = replayfile.align(data, match)
        if not offsets or (q["kills"] and q["share"] < replayfile.MIN_MATCHED_SHARE):
            out = {"v": VERSION, "ok": False, "players": {}}
        else:
            reg = registry or MapRegistry(cache_dir)
            try:
                mi = reg.get(match.map_id, match.map_name)
            except Exception:
                mi = None
            paths = replayfile.round_paths(data, match, offsets)
            casts = replayfile.round_casts(data, match, offsets) if data.get("casts") else None
            out = {"v": VERSION, "ok": True, "map": match.map_name, "casts": bool(casts),
                   "players": match_metrics(match, paths, mi, casts)}
            for p, rows in looks(match, data, offsets, mi).items():            # 5.124
                if p in out["players"]:
                    out["players"][p]["looks"] = rows
            from . import ultpoints                                             # 5.139.0
            u = ultpoints.match_ults(match, data, offsets)
            if u:
                out["ult"] = u
            if casts:                                                           # 5.130
                for p, ab in abilities(match, replayfile.round_cast_slots(data, match, offsets)).items():
                    if p in out["players"]:
                        out["players"][p]["abil"] = ab
    except Exception as e:                      # one odd replay must not break a stats page
        log_.warning("replay metrics for %s: %s", match_id, e)
        return None
    try:
        atomic.write_json(f, out)
    except OSError:
        pass
    return out


def _reread(replays_dir: Path, match_id: str) -> dict | None:
    """The compact data again from the kept .vrf (adds the ability casts), or None if that isn't possible."""
    try:
        vrf = replayfile.vrf_file(replays_dir, match_id)
        if not vrf.is_file():
            return None
        replayfile.ingest(vrf, replays_dir, replays_dir.parent / "cache" / "vrf_work", replayfile.vrfkit_path())
        return replayfile.load(replays_dir, match_id)
    except Exception as e:
        log_.info("replay %s not read again: %s", match_id, e)
        return None


def player(replays_dir: Path, cache_dir: Path, rows: list[dict], puuid: str) -> dict | None:
    """One player's numbers over all his games that have a replay file. None if none has."""
    if not puuid or not Path(replays_dir).exists():
        return None
    reg = None
    deaths = untr = 0
    retakes: list = []
    setups: dict[tuple, list] = defaultdict(lambda: [0, 0])
    areas: dict[tuple, dict] = defaultdict(lambda: defaultdict(int))
    games = 0
    util = {"fights": 0, "util_first": 0, "deaths": 0, "dry_deaths": 0, "games": 0}
    first_cast: dict[str, list[float]] = {"attack": [], "defense": []}
    abil: dict[tuple, list] = {}                           # 5.130: (agent, key) -> [casts, followed, lost]
    fights = caught = 0                                    # 5.124
    open_: dict[tuple, dict] = {}
    for r in rows:
        mid = str(r.get("match_id") or "").lower()
        if r.get("source") != "full" or not replayfile.has_replay(Path(replays_dir), mid):
            continue
        if reg is None:
            reg = MapRegistry(cache_dir)
        m = for_match(replays_dir, cache_dir, mid, reg)
        if not m or not m.get("ok"):
            continue
        me = (m.get("players") or {}).get(puuid)
        if not me:
            continue
        games += 1
        deaths += me["deaths"]
        untr += me["untradeable"]
        retakes += me["retakes"]
        if me.get("util"):
            util["games"] += 1
            for k in ("fights", "util_first", "deaths", "dry_deaths"):
                util[k] += me["util"][k]
            for side, t in me["util"]["first_cast"]:
                first_cast.setdefault(side, []).append(t)
        ab = me.get("abil")
        if ab:
            for key, c in ab["keys"].items():
                a = abil.setdefault((ab["agent"], key), [0, 0, 0])
                for i in range(3):
                    a[i] += c[i]
        for side, where, frm, watching, off_deg, was_caught in me.get("looks") or []:
            fights += 1
            if not was_caught:
                continue
            caught += 1
            g = open_.setdefault((r.get("map") or m.get("map") or "?", side, where, frm),
                                 {"n": 0, "watching": defaultdict(int), "off": []})
            g["n"] += 1
            g["off"].append(off_deg)
            if watching:
                g["watching"][watching] += 1
        for side, zone, area, won in me["setups"]:
            key = (r.get("map") or m.get("map") or "?", side, zone)
            setups[key][0] += 1
            setups[key][1] += won
            areas[key][area] += 1
    if not games:
        return None
    arrived = [x for x in retakes if x is not None]
    sets = []
    for (mp, side, zone), (n, won) in setups.items():
        top_area = max(areas[(mp, side, zone)].items(), key=lambda kv: kv[1])[0]
        sets.append({"map": mp, "side": side, "zone": zone, "area": top_area, "rounds": n, "won": won, "wr": won / n})
    sets.sort(key=lambda s: (s["map"], s["side"], -s["rounds"]))
    angles = sorted(({"map": mp, "side": side, "where": where, "from": frm, "n": g["n"],
                      "watching": max(g["watching"].items(), key=lambda kv: kv[1])[0] if g["watching"] else "",
                      "off": round(sum(g["off"]) / len(g["off"]))}
                     for (mp, side, where, frm), g in open_.items()), key=lambda a: (-a["n"], a["map"]))
    return {"games": games, "deaths": deaths, "untradeable": untr,
            "untradeable_share": untr / deaths if deaths else None,
            "retakes": len(retakes), "retake_arrived": len(arrived),
            "retake_s": round(sum(arrived) / len(arrived), 1) if arrived else None,
            "setups": sets,
            "looks": {"fights": fights, "caught": caught, "share": caught / fights if fights else None,
                      "angles": angles} if fights else None,
            "abilities": [{"agent": ag, "key": key, "n": c[0], "follow": c[1] / c[0], "lost": c[2] / c[0]}
                          for (ag, key), c in sorted(abil.items(), key=lambda kv: -kv[1][0]) if c[0]],
            "util": {**util,
                     "first_share": util["util_first"] / util["fights"] if util["fights"] else None,
                     "dry_share": util["dry_deaths"] / util["deaths"] if util["deaths"] else None,
                     "first_cast": {s: (round(sorted(v)[len(v) // 2], 1) if v else None) for s, v in first_cast.items()}}
            if util["games"] else None}


def ults(replays_dir: Path, cache_dir: Path, rows: list[dict], puuid: str) -> dict | None:
    """5.139.0: the player's ultimates and orbs over his games with a replay file (rows newest first)."""
    from . import ultpoints
    if not puuid or not Path(replays_dir).exists():
        return None
    reg = MapRegistry(cache_dir)
    games = []
    for r in rows:
        mid = str(r.get("match_id") or "").lower()
        if r.get("source") != "full" or not replayfile.has_replay(Path(replays_dir), mid):
            continue
        m = for_match(replays_dir, cache_dir, mid, reg)
        if m and m.get("ult"):
            games.append((r, m["ult"], r.get("agent") or "", r.get("map") or m.get("map") or "?"))
    return ultpoints.player(games, puuid, ultpoints.learn_costs([g[1] for g in games])) if games else None


def setup_notes(p: dict, min_rounds: int = 6) -> list[str]:
    """Plain lines for the coach: per map and side, the spot played most and spots that lose a lot."""
    out = []
    by: dict[tuple, list] = defaultdict(list)
    for s in p.get("setups") or []:
        by[(s["map"], s["side"])].append(s)
    for (mp, side), ss in sorted(by.items()):
        total = sum(s["rounds"] for s in ss)
        if total < min_rounds:
            continue
        main = max(ss, key=lambda s: s["rounds"])
        line = (f"{mp} {side}: at {int(SETUP_S)} s mostly {main['zone']} ({main['area']}) in {main['rounds']} of "
                f"{total} rounds, {main['wr']:.0%} won")
        bad = [s for s in ss if s["rounds"] >= min_rounds and s["wr"] <= 0.35 and s is not main]
        if bad:
            line += "; losing spot: " + ", ".join(f"{s['zone']} ({s['area']}) {s['won']}/{s['rounds']}" for s in bad)
        out.append(line)
    return out


def facts(p: dict | None, ult: dict | None = None) -> dict | None:
    """Compact block for the coach."""
    if not p:
        return None
    from .evidence import confidence
    out = {"games_with_replay": p["games"],
           "note": "from the game's replay files: positions of all ten players through the whole round"}
    if p["deaths"]:
        out["untradeable_deaths"] = (f"{p['untradeable_share']:.0%} of {p['deaths']} deaths: no teammate within "
                                     f"{int(TRADE_M)} m then or in the next {int(TRADE_S)} s "
                                     f"({confidence(p['deaths'], 60)})")
    if p["retakes"]:
        out["retake_arrival"] = (f"reached the spike in {p['retake_arrived']} of {p['retakes']} retake rounds"
                                 + (f", after {p['retake_s']} s on average" if p["retake_s"] is not None else "")
                                 + f" ({confidence(p['retakes'], 20)})")
    u = p.get("util")
    if u and u["fights"]:
        out["utility"] = (f"used an ability before {u['util_first']} of {u['fights']} first fights of a round; "
                          f"died without using any in {u['dry_deaths']} of {u['deaths']} deaths"
                          + "".join(f"; first ability on {s} after {v} s (median)" if v is not None and v >= 0 else
                                    (f"; first ability on {s} already in the buy phase (median)" if v is not None else "")
                                    for s, v in u["first_cast"].items())
                          + f" ({confidence(u['fights'], 40)})")
    ab = [a for a in p.get("abilities") or [] if a["n"] >= 10][:4]
    if ab:                                                 # 5.130
        out["ability_follow_up"] = (f"after your ability casts, a team kill within {int(FOLLOW_S)} s / you dying without one: "
                                    + "; ".join(f"{a['agent']} {a['key']} {a['follow']:.0%} / {a['lost']:.0%} of {a['n']}"
                                                for a in ab))
    lk = p.get("looks")
    if lk and lk["fights"]:
        line = (f"killed while looking away (the killer more than {int(LOOK_AWAY)} degrees off your view) in "
                f"{lk['caught']} of {lk['fights']} gunfight deaths ({confidence(lk['fights'], 40)})")
        opens = [a for a in lk["angles"] if a["n"] >= 2][:4]
        if opens:
            line += "; open angles: " + "; ".join(
                f"{a['map']} {a['side']}, at {a['where']} killed from {a['from']}"
                + (f" while watching {a['watching']}" if a["watching"] else "") + f" ({a['n']}x)" for a in opens)
        out["caught_looking_away"] = line
    if ult:                                                # 5.139.0
        from . import ultpoints
        ul = ultpoints.lines(ult)
        if ul:
            out["ultimates"] = " ".join(ul) + f" ({confidence(ult['rounds'], 100)})"
    notes = setup_notes(p)
    if notes:
        out["setups"] = notes[:8]
    return out


_pool_files: dict[str, tuple] = {}                         # path -> (mtime_ns, size, {(agent, key): [n, f, l]})


def ability_pool(replays_dir: Path, exclude: str = "") -> dict[tuple, dict]:
    """(agent, key) -> {n, follow, lost} over every player in every replay on the server but `exclude` (5.130)."""
    tot: dict[tuple, list] = defaultdict(lambda: [0, 0, 0])
    for f in Path(replays_dir).glob("*.metrics.json") if Path(replays_dir).exists() else []:
        try:
            st = f.stat()
            have = _pool_files.get(str(f))
            if have is None or have[:2] != (st.st_mtime_ns, st.st_size):
                m = json.loads(f.read_text())
                per = {}
                if m.get("v") == VERSION and m.get("ok"):
                    for p, o in (m.get("players") or {}).items():
                        ab = o.get("abil")
                        if ab:
                            per[p] = ab
                have = _pool_files[str(f)] = (st.st_mtime_ns, st.st_size, per)
        except (OSError, ValueError):
            continue
        for p, ab in have[2].items():
            if p == exclude:
                continue
            for key, c in ab["keys"].items():
                t = tot[(ab["agent"], key)]
                for i in range(3):
                    t[i] += c[i]
    return {k: {"n": v[0], "follow": v[1] / v[0], "lost": v[2] / v[0]} for k, v in tot.items() if v[0]}
