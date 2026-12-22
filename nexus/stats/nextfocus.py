"""5.144.0: one focus for your next match, checked by Nexus afterwards, and the record of all of them.

**Which one**: for each habit, how many rounds it costs you: how often it happens per 24 rounds, times how much less
often those rounds are won than your other rounds with a death. The costliest one is the focus (one a report started an
experiment for goes first). Kept two matches in a row: the next one. Not kept four times in a row: another one too,
because a tip that doesn't help shouldn't be repeated forever.

**The target** is a bit better than your usual number (STEP), for the rounds that match really had. After the match it
says kept or not, with the rounds where it happened.

**The record**: per focus how many matches, how often kept, and the number before against during. Stored per player in
stats/next_focus.json. Each new focus also starts an experiment (stats/experiments.py) where that measures the same."""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

from .. import atomic
from . import deathreview, permatch
from .experiments import METRICS as MEASURED

GAMES = 20                 # your usual number: the last 20 matches with round data
STEP = 0.75                # the target: three quarters of your usual number
MIN_ROUNDS = 100           # before that no focus: too little to say what costs you
MIN_SIDE = 8               # rounds with it, and with another death, before a cost counts
KEPT_ENOUGH, MISSED_ENOUGH = 2, 4
LOG_MAX = 200
PER = 24

# key: (title, what counts, what to do in the match)
FOCUS = {
    "isolated": ("Don't die alone", "deaths with no teammate within 15 m",
                 "Before every peek, check where your nearest teammate is. Too far to trade you: wait or go back to him."),
    "untraded": ("Die where you get traded", "deaths nobody traded within 3 s",
                 "Say when you take a fight, and take it when a teammate can swing right after you."),
    "opening": ("Don't be the first to die", "rounds where you died first",
                "In the first 30 seconds, only take a fight with utility or a teammate ready. Otherwise hold and wait for info."),
    "ahead": ("Stay alive when you're ahead", "deaths while your team had more players alive",
              "Up a player: no more solo peeks. Stay together and let them come to you."),
}


def _when(iso) -> float:
    try:
        return datetime.fromisoformat(str(iso or "").replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def of_match(match, puuid: str) -> dict | None:
    """{"rounds": n, "map", "died": [[round, won]], key: [[round, won]]} for one player."""
    me = match.players.get(puuid)
    if me is None or not match.rounds:
        return None
    ds = {d["round"]: d for d in deathreview.deaths(match, puuid)}
    out: dict = {"rounds": len(match.rounds), "map": match.map_name, "died": [], **{k: [] for k in FOCUS}}
    for rnd in match.rounds:
        d = ds.get(rnd.index + 1)
        if d is None:
            continue
        x = [rnd.number, int(rnd.winning_team == me.team)]
        out["died"].append(x)
        left = {t: len(match.players_on(t)) for t in match.teams}
        ks = sorted(rnd.kills, key=lambda k: k.t_round_ms)
        for i, k in enumerate(ks):
            if k.victim == puuid:
                them = sum(v for t, v in left.items() if t != me.team)
                if i == 0:
                    out["opening"].append(x)
                if left.get(me.team, 0) > them:
                    out["ahead"].append(x)
                break
            if k.victim_team in left:
                left[k.victim_team] -= 1
        if d["isolated"]:
            out["isolated"].append(x)
        if not d["traded"]:
            out["untraded"].append(x)
    return out


def collect(rows: list[dict], cache_dir: Path, puuid: str, load, limit: int = GAMES * 3) -> list[dict]:
    """Your matches with round data, newest first: [{"id", "at", ...of_match}]."""
    out = []
    for r in sorted((r for r in rows if r.get("source") == "full" and r.get("match_id")),
                    key=lambda r: str(r.get("started_at") or ""), reverse=True):
        f = Path(cache_dir) / "matches" / f"{r['match_id']}.json"
        if len(out) >= limit or not f.is_file():
            continue

        def compute(f=f):
            try:
                return of_match(load(f), puuid), True
            except Exception:                            # noqa: BLE001 (a broken cache file: skip it)
                return None, False
        x = permatch.cached("nextfocus", f, puuid, compute)
        if x:
            out.append({"id": r["match_id"], "at": _when(r.get("started_at")), **x})
    return out


def costs(ms: list[dict]) -> list[dict]:
    """Per focus over these matches: {key, n, per (a match of 24 rounds), cost (rounds per 24), rounds}, costliest first."""
    rounds = sum(m["rounds"] for m in ms)
    out = []
    for k in FOCUS:
        hit = [x for m in ms for x in m[k]]
        rest = [x for m in ms for x in m["died"] if x not in m[k]]
        cost = 0.0
        if len(hit) >= MIN_SIDE and len(rest) >= MIN_SIDE:
            wr = lambda xs: (sum(x[1] for x in xs) + 2) / (len(xs) + 4)  # noqa: E731 (few rounds: pulled to a half)
            cost = max(0.0, wr(rest) - wr(hit)) * len(hit) / rounds * PER
        out.append({"key": k, "n": len(hit), "per": round(PER * len(hit) / rounds, 1) if rounds else 0.0,
                    "cost": round(cost, 2), "rounds": rounds})
    return sorted(out, key=lambda x: (-x["cost"], -x["n"]))


def allowed(per: float, rounds: int) -> int:
    """How often it may happen in a match of so many rounds to count as kept."""
    return max(0, round(STEP * per * rounds / PER))


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self) -> dict:
        try:
            d = json.loads(self.path.read_text())
            return d if isinstance(d, dict) and isinstance(d.get("log"), list) else {"now": None, "log": []}
        except (OSError, ValueError):
            return {"now": None, "log": []}

    def save(self, d: dict) -> None:
        d["log"] = d["log"][-LOG_MAX:]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_json(self.path, d, ensure_ascii=False)


def _streak(log: list[dict], start: float) -> tuple[int, int]:
    """Matches kept / not kept in a row, the newest ones of the current focus."""
    own = [x["kept"] for x in log if x["since"] == start]
    kept = next((i for i, k in enumerate(reversed(own)) if not k), len(own))
    missed = next((i for i, k in enumerate(reversed(own)) if k), len(own))
    return kept, missed


def pick(ms: list[dict], log: list[dict], first: str = "") -> dict | None:
    """The next focus from your last matches: first (a report's), else the costliest one you didn't just have."""
    base = ms[:GAMES]
    if sum(m["rounds"] for m in base) < MIN_ROUNDS:
        return None
    cs = costs(base)
    recent = []
    for x in reversed(log):
        if x["key"] not in recent:
            recent.append(x["key"])
    todo = [c for c in cs if c["n"]]
    fresh = [c for c in todo if c["key"] not in recent[:1]]
    return next((c for c in todo if c["key"] == first), None) or next((c for c in fresh if c["cost"] > 0), None) \
        or (max(fresh, key=lambda c: c["n"]) if fresh else None)


def _start(c: dict, at: float, by: str) -> dict:
    return {"key": c["key"], "at": at, "per": c["per"], "cost": c["cost"], "rounds": c["rounds"], "by": by}


def update(store: Store, ms: list[dict], report_focus: str = "", now: float | None = None) -> dict:
    """Check every match since the focus was set (oldest first), move on when it's time, and keep one focus going.
    ms: collect(). -> the stored dict."""
    d = store.load()
    before = json.dumps(d, sort_keys=True)
    seen = {x["id"] for x in d["log"]}
    for m in sorted(ms, key=lambda m: m["at"]):
        cur = d["now"]
        if not cur or m["at"] <= cur["at"] or m["id"] in seen:
            continue
        hits = [x[0] for x in m[cur["key"]]]
        lim = allowed(cur["per"], m["rounds"])
        d["log"].append({"key": cur["key"], "since": cur["at"], "id": m["id"], "at": m["at"], "map": m["map"], "rounds": m["rounds"],
                         "hits": hits, "allowed": lim, "per": cur["per"], "kept": len(hits) <= lim})
        kept, missed = _streak(d["log"], cur["at"])
        if kept >= KEPT_ENOUGH or missed >= MISSED_ENOUGH:
            c = pick([x for x in ms if x["at"] <= m["at"]], d["log"])
            d["now"] = _start(c, m["at"], "") if c else None
    if d["now"] is None and ms:
        c = pick(ms, d["log"], report_focus)
        if c:
            d["now"] = _start(c, max(ms[0]["at"], 0.0) if now is None else now, "report" if c["key"] == report_focus else "")
    if json.dumps(d, sort_keys=True) != before:
        store.save(d)
    return d


def choose(store: Store, ms: list[dict], key: str, now: float | None = None) -> bool:
    """Pick one yourself (from the page)."""
    c = next((c for c in costs(ms[:GAMES]) if c["key"] == key), None)
    if c is None or not c["n"]:
        return False
    d = store.load()
    d["now"] = _start(c, now or time.time(), "you")
    store.save(d)
    return True


def view(d: dict) -> dict:
    """For the pages: {"now": the focus with its texts and target, "last": the newest check, "past": per focus ...}."""
    cur, out = d.get("now"), {"now": None, "last": None, "past": []}
    text = lambda k: dict(zip(("title", "what", "do"), FOCUS[k]))  # noqa: E731
    if cur and cur["key"] in FOCUS:
        own = [x for x in d["log"] if x["since"] == cur["at"]]
        kept, missed = _streak(d["log"], cur["at"])
        out["now"] = {**cur, **text(cur["key"]), "target": allowed(cur["per"], PER), "checks": len(own), "kept_row": kept,
                      "missed_row": missed}
    log = [x for x in d["log"] if x["key"] in FOCUS]
    if log:
        x = log[-1]
        out["last"] = {**x, **text(x["key"]), "refs": [(x["id"], r, x["map"]) for r in x["hits"][:5]], "n": len(x["hits"]),
                       "usual": round(x["per"] * x["rounds"] / PER, 1)}
    groups: dict[float, list] = {}
    for x in log:
        groups.setdefault(x["since"], []).append(x)
    for since, xs in groups.items():
        rounds = sum(x["rounds"] for x in xs)
        during = round(PER * sum(len(x["hits"]) for x in xs) / rounds, 1) if rounds else 0.0
        was = xs[0]["per"]
        ch = "early" if len(xs) < 3 else "better" if during <= 0.85 * was else "worse" if during >= 1.15 * was else "same"
        out["past"].append({"since": since, "until": xs[-1]["at"], **text(xs[0]["key"]), "key": xs[0]["key"], "matches": len(xs),
                            "kept": sum(x["kept"] for x in xs), "before": was, "during": during, "change": ch,
                            "open": bool(cur and cur["at"] == since),
                            "checks": [{"map": x["map"], "at": x["at"], "id": x["id"], "n": len(x["hits"]), "allowed": x["allowed"],
                                        "kept": x["kept"], "first": x["hits"][0] if x["hits"] else None} for x in xs]})
    out["past"].sort(key=lambda g: -g["since"])
    return out


def measured(key: str) -> bool:
    return key in MEASURED
