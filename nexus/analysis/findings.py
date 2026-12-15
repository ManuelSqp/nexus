"""5.11: code finds what cost rounds; the model only ranks and words it (coach/findings_coach.py).

Every finding is a fact checked against the timeline, numbered F1, F2, … so the coaching can cite it:

    F3  R7 0:42 B Main  Ka (Jett) died untraded, first death of the round, nobody within 15 m  (round lost)

Kinds (each with the team it's about):
    opening      the first death of the round was ours
    untraded     one of ours died and the killer wasn't killed back within 5 s
    isolated     one of ours died with no teammate within 18 m
    lead_thrown  we were a player up (or more) and lost the round
    post_plant   we planted and lost the round
    retake       they planted, we had the players for a retake and didn't defuse
    buy          we lost a full buy against an eco or a force, or bought split (half the team saved)
    plan         5.33: against the playbook's economy_rules (forced below its credits, didn't save after a lost
                 pistol, didn't force the last round of the half)
    utility      5.32 (replay file only): one of ours died in a lost round without having used any ability in it,
                 or we took the round's first fight on attack before any of us used an ability (dry)

A death gets one finding with all its tags (opening + untraded + isolated), so one moment is never counted three
times. Findings read only the timeline (timeline.py), never the raw match data."""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .. import atomic
from .core import ISOLATION_UNITS, TRADE_WINDOW_MS, UNITS_PER_METER
from ..timeline import TRound, Timeline

TRADE_S = TRADE_WINDOW_MS / 1000
ISOLATED_M = ISOLATION_UNITS / UNITS_PER_METER
KINDS = {
    "opening": "First death of the round",
    "untraded": "Died untraded",
    "isolated": "Died alone",
    "lead_thrown": "Lead thrown",
    "post_plant": "Post-plant lost",
    "retake": "Retake not made",
    "buy": "Buy",
    "utility": "Utility",
    "plan": "Against the playbook",
}
# 5.33: the playbook's machine-checked economy rules (economy_rules: in the YAML)
RULES = {"min_credits_to_force": int, "save_after_lost_pistol": bool, "force_last_round_of_half": bool}
FULL = "full buy"
CHEAP = ("eco", "force/half buy")


@dataclass
class Finding:
    id: str
    round: int
    t: float                         # seconds into the round
    kind: str                        # the main kind (see KINDS)
    tags: list[str]
    team: str
    players: list[str]               # puuids it's about
    where: str
    text: str
    lost: bool                       # the round was lost
    weight: float                    # how much it likely cost (for ordering; the model ranks again)
    numbers: dict = field(default_factory=dict)

    def line(self) -> str:
        return f"{self.id} R{self.round} {_clock(self.t)}{' ' + self.where if self.where else ''}: {self.text}" + \
               (" (round lost)" if self.lost else " (round won)")


def _clock(t: float) -> str:
    return f"{int(t // 60)}:{int(t % 60):02d}"


def _where(map_info, x, y) -> str:
    if map_info is None or x is None:
        return ""
    try:
        return map_info.area(x, y)
    except Exception:                        # noqa: BLE001 (a missing callout never stops the findings)
        return ""


def _alive(r: TRound, team_of: dict[str, str], team: str, t: float) -> int:
    n = sum(1 for p, tm in team_of.items() if tm == team)
    return n - sum(1 for e in r.deaths() if e.t < t and team_of.get(e.target) == team)


def _nearest_teammate_m(r: TRound, team_of: dict[str, str], victim: str, t: float) -> float | None:
    """Metres to the nearest teammate alive at `t`, from the best samples there are (None: unknown)."""
    me = next((e for e in r.deaths() if e.target == victim and abs(e.t - t) < 0.01), None)
    if me is None or me.x is None:
        return None
    dead = {e.target for e in r.deaths() if e.t < t}
    best = None
    for p, tm in team_of.items():
        if tm != team_of.get(victim) or p == victim or p in dead:
            continue
        s = r.at(p, t, max_gap=1.0)
        if s is None:
            continue
        d = ((s.x - me.x) ** 2 + (s.y - me.y) ** 2) ** 0.5 / UNITS_PER_METER
        best = d if best is None else min(best, d)
    return best


def rules_of(*docs) -> dict:
    """5.33: economy_rules from parsed playbooks (later ones win), only the known keys with the right type."""
    out: dict = {}
    for d in docs:
        er = d.get("economy_rules") if isinstance(d, dict) else None
        if not isinstance(er, dict):
            continue
        for k, typ in RULES.items():
            v = er.get(k)
            if typ is bool and isinstance(v, bool):
                out[k] = v
            elif typ is int and isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
                out[k] = int(v)
    return out


def find(tl: Timeline, team: str, map_info=None, focus: str | None = None, rules: dict | None = None) -> list[Finding]:
    """The findings about `team` (and, with `focus`, only those that involve that player or the whole team).
    rules (5.33): the playbook's economy_rules (rules_of)."""
    out: list[Finding] = []
    opp = next((t for t in tl.teams if t != team), "")
    names = tl.names

    def add(r: TRound, t: float, kind: str, tags: list[str], players: list[str], where: str, text: str,
            weight: float, **numbers) -> None:
        out.append(Finding("", r.number, round(t, 1), kind, tags, team, players, where, text, r.winner != team,
                           round(weight + (1.0 if r.winner != team else 0.0), 2), numbers))

    rules = rules or {}
    for i_r, r in enumerate(tl.rounds):
        deaths = r.deaths()
        lost = r.winner != team
        # ---- 5.33: the playbook's economy rules
        ours = r.buys.get(team, "")
        prev = tl.rounds[i_r - 1] if i_r > 0 else None
        nxt = tl.rounds[i_r + 1] if i_r + 1 < len(tl.rounds) else None
        cr = r.credits.get(team)
        if rules.get("min_credits_to_force") and ours in ("force/half buy", "light buy") and cr \
                and prev is not None and prev.buys.get(team) != "pistol" and cr < rules["min_credits_to_force"]:
            add(r, 0, "plan", ["plan", "force"], [], "", f"forced ({ours}) with about {cr} team credits; the playbook "
                f"says force only from {rules['min_credits_to_force']}", 0.6, credits=cr)
        if rules.get("save_after_lost_pistol") and prev is not None and prev.buys.get(team) == "pistol" \
                and prev.winner != team and ours not in ("eco", ""):
            add(r, 0, "plan", ["plan", "save"], [], "", f"bought ({ours}) after the lost pistol round; the playbook says "
                "save", 0.6)
        if rules.get("force_last_round_of_half") and nxt is not None and nxt.buys.get(team) == "pistol" and ours == "eco":
            add(r, 0, "plan", ["plan", "last_round"], [], "", "saved on the last round of the half; the playbook says "
                "force it", 0.6)
        # ---- deaths of ours: opening / untraded / isolated, one finding per death
        for i, e in enumerate(deaths):
            if tl.team_of.get(e.target) != team:
                continue
            tags = []
            if i == 0:
                tags.append("opening")
            traded = any(k.target == e.actor and tl.team_of.get(k.actor) == team and 0 <= k.t - e.t <= TRADE_S
                         for k in deaths[i + 1:]) if e.actor else True
            if not traded:
                tags.append("untraded")
            near = _nearest_teammate_m(r, tl.team_of, e.target, e.t)
            alone = near is not None and near > ISOLATED_M
            if alone:
                tags.append("isolated")
            if not tags or tags == ["opening"] and traded:
                continue                       # a traded opening duel is part of the game
            us, them = _alive(r, tl.team_of, team, e.t), _alive(r, tl.team_of, opp, e.t)
            bits = []
            if "opening" in tags:
                bits.append("first death of the round")
            bits.append("untraded" if not traded else "traded")
            if near is not None:
                bits.append(f"nearest teammate {near:.0f} m away" if alone else f"teammate {near:.0f} m away")
            add(r, e.t, tags[0], tags, [e.target],
                _where(map_info, e.x, e.y), f"{names.get(e.target, '?')} died ({', '.join(bits)}), {us}v{them} before",
                (1.0 if "opening" in tags else 0.5) + (0.7 if not traded else 0) + (0.4 if alone else 0),
                alive=[us, them], nearest_m=None if near is None else round(near, 1))
        # ---- a lead thrown: we were up and lost
        if lost:
            best, at = 0, None
            for e in deaths:
                us, them = _alive(r, tl.team_of, team, e.t + 0.01), _alive(r, tl.team_of, opp, e.t + 0.01)
                if us - them > best and us > 0:
                    best, at = us - them, (e, us, them)
            if at is not None and best >= 1:
                e, us, them = at
                add(r, e.t, "lead_thrown", ["lead_thrown"], [], "", f"we were {us}v{them} after this kill and lost the round",
                    0.8 + 0.4 * best, lead=best)
        # ---- spike: post-plant and retake
        plant = next((e for e in r.events if e.kind == "plant"), None)
        defused = any(e.kind == "defuse" for e in r.events)
        if plant is not None:
            us, them = _alive(r, tl.team_of, team, plant.t), _alive(r, tl.team_of, opp, plant.t)
            if plant.team == team and lost:
                add(r, plant.t, "post_plant", ["post_plant"], [plant.actor], plant.detail or "",
                    f"planted {plant.detail or ''} {us}v{them} and lost the round"
                    + (" (defused)" if defused else ""), 0.8 + 0.3 * max(0, us - them), alive=[us, them])
            elif plant.team == opp and lost and us >= them and us > 0:
                add(r, plant.t, "retake", ["retake"], [], plant.detail or "",
                    f"they planted {plant.detail or ''}, we were {us}v{them} and didn't defuse", 0.9, alive=[us, them])
        # ---- 5.32: utility (only when the replay file gave this round's casts)
        if r.casts:
            ours_cast = sorted(t for p, ts in r.casts.items() if tl.team_of.get(p) == team for t in ts)
            if deaths and r.attackers == team and (not ours_cast or ours_cast[0] > deaths[0].t):
                first = deaths[0]
                add(r, first.t, "utility", ["utility", "dry"], [], _where(map_info, first.x, first.y),
                    "took the first fight on attack before any of us used an ability", 0.6, casts_before=0)
            if lost:
                for e in deaths:
                    if tl.team_of.get(e.target) != team:
                        continue
                    if not any(t <= e.t for t in r.casts.get(e.target) or []):
                        add(r, e.t, "utility", ["utility", "unused"], [e.target], _where(map_info, e.x, e.y),
                            f"{names.get(e.target, '?')} died without having used any ability this round", 0.5)
        # ---- buys
        theirs = r.buys.get(opp, "")
        if lost and ours == FULL and theirs in CHEAP:
            add(r, 0, "buy", ["buy"], [], "", f"lost a full buy against their {theirs}", 0.9)
    if focus:
        out = [f for f in out if not f.players or focus in f.players]
    out.sort(key=lambda f: (f.round, f.t))
    for n, f in enumerate(out, 1):
        f.id = f"F{n}"
    return out


def as_dicts(fs: list[Finding]) -> list[dict]:
    return [asdict(f) | {"line": f.line()} for f in fs]


def by_round(fs: list[dict]) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = {}
    for f in fs:
        out.setdefault(int(f["round"]), []).append(f)
    return out


# ---------------------------------------------------------------------------- 5.32: rounds like this one
HISTORY_MAX = 30                    # matches kept per player
SIMILAR_MIN = 2                     # shown when the same thing happened in at least this many earlier matches


def _key(f: dict) -> str:
    return f"{f['kind']}|{f.get('where') or ''}"


def _read(path: Path) -> list[dict]:
    try:
        d = json.loads(Path(path).read_text())
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def with_history(path: Path, match_id: str, map_name: str, found: list[dict], rounds: int | None = None) -> list[dict]:
    """Marks each finding that also happened (same kind, same place) in earlier matches on this map: "also in 3 of
    your last 8 matches on Ascent" (numbers.similar), then remembers this match's findings (this match again: replaced):
    their keys, and how many of each kind in how many rounds (for progress()).
    path: the player's findings_history.json."""
    hist = [h for h in _read(path) if h.get("match_id") != match_id]
    same_map = [h for h in hist if h.get("map") == map_name][-10:]
    for f in found:
        k = _key(f)
        n = sum(1 for h in same_map if k in (h.get("keys") or []))
        if n >= SIMILAR_MIN:
            f.setdefault("numbers", {})["similar"] = [n, len(same_map)]
            note = f" [also in {n} of your last {len(same_map)} matches on {map_name}]"
            f["text"] = f.get("text", "") + note
            if "line" in f:
                f["line"] = f["line"] + note
    counts: dict[str, int] = {}
    for f in found:
        counts[f["kind"]] = counts.get(f["kind"], 0) + 1
    hist.append({"match_id": match_id, "map": map_name, "at": int(time.time()),
                 "keys": sorted({_key(f) for f in found}), "counts": counts, "rounds": rounds})
    _write(path, hist)
    return found


def _write(path: Path, hist: list[dict]) -> None:
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        atomic.write_json(path, hist[-HISTORY_MAX:])
    except OSError:
        pass


# ---------------------------------------------------------------------------- did last report's issues get better?
PER = 24                            # counts per 24 rounds, so a 13-3 and a 13-11 compare
FOCUS_MAX = 3


def focus_kinds(found: list[dict], coaching: dict | None) -> list[str]:
    """The kinds this report puts first: those its issues cite, else the most frequent kinds in lost rounds."""
    kind_of = {f["id"]: f["kind"] for f in found}
    out: list[str] = []
    for i in (coaching or {}).get("issues") or []:
        for fid in i.get("findings") or []:
            k = kind_of.get(fid)
            if k and k not in out:
                out.append(k)
    if not out:
        n: dict[str, int] = {}
        for f in found:
            if f.get("lost"):
                n[f["kind"]] = n.get(f["kind"], 0) + 1
        out = sorted(n, key=lambda k: -n[k])
    return out[:FOCUS_MAX]


def remember_focus(path: Path, match_id: str, kinds: list[str]) -> None:
    hist = _read(path)
    for h in hist:
        if h.get("match_id") == match_id:
            h["focus"] = kinds
    _write(path, hist)


def _rate(h: dict, kind: str) -> float | None:
    if not h.get("rounds"):
        return None
    return round((h.get("counts") or {}).get(kind, 0) * PER / h["rounds"], 1)


def progress(path: Path, match_id: str) -> dict | None:
    """The focus of the newest earlier report, measured again in this match: {"since": match id, "at", "items":
    [{kind, label, before, now, trend}]} with before/now per 24 rounds; None without an earlier report to compare."""
    hist = _read(path)
    now = next((h for h in hist if h.get("match_id") == match_id), None)
    prev = next((h for h in reversed(hist) if h.get("match_id") != match_id and h.get("focus") and h.get("rounds")
                 and (now is None or h.get("at", 0) <= now.get("at", 0))), None)
    if now is None or prev is None or not now.get("rounds"):
        return None
    items = []
    for k in prev["focus"]:
        b, n = _rate(prev, k), _rate(now, k)
        if b is None or n is None:
            continue
        trend = "same" if abs(n - b) < 1 else ("better" if n < b else "worse")
        items.append({"kind": k, "label": KINDS.get(k, k), "before": b, "now": n, "trend": trend})
    return {"since": prev["match_id"], "map": prev.get("map", ""), "at": prev.get("at"), "items": items} if items else None


# ---------------------------------------------------------------------------- 5.43: the habits behind the findings
DRILL_FOR = {"opening": "entry", "isolated": "hold", "untraded": "death", "post_plant": "postplant", "retake": "retake",
             "utility": "lineup"}


def recurring(path: Path, top: int = 8) -> list[dict]:
    """What keeps happening (same kind, same place, same map) in the player's coached matches, worst first:
    {kind, label, where, map, n, of, recent, before, trend ("worse" / "better" / "same"), drill (a drill mode or "")}.
    recent: in the last 5 matches on the map; before: in the ones before (up to 5)."""
    hist = _read(path)
    by_map: dict[str, list[dict]] = {}
    for h in hist:
        by_map.setdefault(h.get("map") or "", []).append(h)
    out = []
    for map_name, ms in by_map.items():
        ms = ms[-10:]
        recent, before = ms[-5:], ms[:-5]
        keys = {k for h in ms for k in h.get("keys") or []}
        for k in keys:
            n = sum(1 for h in ms if k in (h.get("keys") or []))
            if n < SIMILAR_MIN:
                continue
            kind, _, where = k.partition("|")
            r = sum(1 for h in recent if k in (h.get("keys") or []))
            b = sum(1 for h in before if k in (h.get("keys") or []))
            rr, br = r / max(1, len(recent)), (b / len(before) if before else None)
            trend = "same" if br is None or abs(rr - br) < 0.15 else ("worse" if rr > br else "better")
            out.append({"kind": kind, "label": KINDS.get(kind, kind), "where": where, "map": map_name, "n": n,
                        "of": len(ms), "recent": [r, len(recent)], "before": [b, len(before)] if before else None,
                        "trend": trend, "drill": DRILL_FOR.get(kind, "")})
    out.sort(key=lambda x: (-x["n"] / max(1, x["of"]), {"worse": 0, "same": 1, "better": 2}[x["trend"]], -x["n"]))
    return out[:top]


# ------------------------------------------------------------------------------- the week across coached matches
WEEK_S = 7 * 86400
WEEK_MIN = 2                        # coached matches this week before there's a week summary


def _week_rates(entries: list[dict]) -> tuple[dict[str, float], dict[str, int], int]:
    """Kinds per 24 rounds over these matches, in how many of them each kind happened, and the rounds."""
    rounds = sum(int(e.get("rounds") or 0) for e in entries)
    counts: dict[str, int] = {}
    matches: dict[str, int] = {}
    for e in entries:
        for k, n in (e.get("counts") or {}).items():
            counts[k] = counts.get(k, 0) + int(n)
            matches[k] = matches.get(k, 0) + (1 if n else 0)
    return ({k: round(n * PER / rounds, 1) for k, n in counts.items()} if rounds else {}), matches, rounds


def week(path: Path, now: float | None = None) -> dict | None:
    """The last 7 days of coached matches against the 7 before: per kind the rate per 24 rounds, the trend, and
    the focus for next week (the kind that happened in the most of this week's matches, then the most often).
    None below WEEK_MIN matches this week (or before reports counted rounds)."""
    import time as _t
    now = now or _t.time()
    hist = [h for h in _read(path) if h.get("rounds")]
    this = [h for h in hist if now - h.get("at", 0) <= WEEK_S]
    before = [h for h in hist if WEEK_S < now - h.get("at", 0) <= 2 * WEEK_S]
    if len(this) < WEEK_MIN:
        return None
    rate, seen, rounds = _week_rates(this)
    prev, _, prev_rounds = _week_rates(before)
    items = []
    for k in sorted(rate, key=lambda k: (-rate[k], k)):
        b = prev.get(k, 0.0) if prev_rounds else None
        trend = None if b is None else ("same" if abs(rate[k] - b) < 1 else ("better" if rate[k] < b else "worse"))
        items.append({"kind": k, "label": KINDS.get(k, k), "now": rate[k], "before": b, "trend": trend,
                      "matches": seen.get(k, 0)})
    focus = max(items, key=lambda x: (x["matches"], x["now"])) if items else None    # in the most matches, then most
    return {"matches": len(this), "rounds": rounds, "before_matches": len(before), "items": items[:5], "focus": focus}


TEAM_DAYS = 30
TEAM_KINDS = 6


def team_costs(paths: dict[str, Path], now: float | None = None, days: int = TEAM_DAYS) -> dict | None:
    """What cost rounds across a team: each member's coached matches of the last `days`, per kind per 24 rounds.
    paths: member name -> findings_history.json. {"members": [{name, matches, rounds}], "rows": [{kind, label,
    team, by: {name: rate or None}, worst}]}; team = all members' counts over all their rounds. None without data."""
    import time as _t
    now = now or _t.time()
    members, rows_by = [], {}
    tot_counts: dict[str, int] = {}
    tot_rounds = 0
    for name, path in paths.items():
        recent = [h for h in _read(path) if h.get("rounds") and now - h.get("at", 0) <= days * 86400]
        rate, _, rounds = _week_rates(recent)
        members.append({"name": name, "matches": len(recent), "rounds": rounds})
        rows_by[name] = rate if rounds else None
        tot_rounds += rounds
        for h in recent:
            for k, n in (h.get("counts") or {}).items():
                tot_counts[k] = tot_counts.get(k, 0) + int(n)
    if not tot_rounds:
        return None
    team = {k: round(n * PER / tot_rounds, 1) for k, n in tot_counts.items()}
    rows = []
    for k in sorted(team, key=lambda k: (-team[k], k))[:TEAM_KINDS]:
        by = {m["name"]: (rows_by[m["name"]].get(k, 0.0) if rows_by[m["name"]] is not None else None) for m in members}
        known = {n: v for n, v in by.items() if v is not None}
        worst = max(known, key=known.get) if known and max(known.values()) > 0 else None
        rows.append({"kind": k, "label": KINDS.get(k, k), "team": team[k], "by": by, "worst": worst})
    return {"members": members, "rows": rows, "days": days}
