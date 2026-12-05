"""How good the coach is for you (5.27): your 👍 / 👎 on the reports' lines over time, and why a line was wrong.

Since 2.22 every line of a report has 👍 / 👎 (liked lines become examples for the next reports, disliked ones what to
avoid). 5.27 adds a reason to a 👎 (it didn't happen, wrong round or player, true but not useful, too vague, bad
advice: the coach is told the reason too) and keeps the report's model, engine and map with each vote. Coach ›
Quality then shows, for your own players: how many of the lines you rated helped, week by week, and where the coach is
weak: by kind of line (about you, about the team, key moments), by reason, by model and by map, with your latest 👎."""
from __future__ import annotations

import datetime
import json
from pathlib import Path

from ..coach.engine import WHY_PROMPT  # noqa: F401  (the same reasons, as the coach is told them)

WHY = {"made_up": "It didn't happen", "wrong_round": "Wrong round or player", "not_useful": "True, but not useful",
       "vague": "Too vague", "wrong_advice": "Bad advice"}
WHO = {"you": "About you", "team": "About the team", "key": "Key moments"}
WEEKS = 8
MIN_GROUP = 5                 # votes before a group (a map, a model, …) counts as weak or strong


def votes_of(store, uid: int) -> list[dict]:
    """Every vote on the reports of this account's players (with the player's id)."""
    out = []
    for p in store.profiles(uid):
        try:
            vs = json.loads((store.profile_dir(p.id) / "feedback_votes.json").read_text()).get("votes", [])
        except (OSError, ValueError):
            continue
        out.extend({**v, "pid": p.id, "player": p.riot_id} for v in vs if isinstance(v, dict) and v.get("vote") in ("up", "down"))
    return out


def report_meta(store, j) -> dict:
    """The report's model, engine and map (from its JSON), for a vote."""
    path = store.resolve(j.json_path) if getattr(j, "json_path", "") else None
    meta = {}
    if path is not None:
        try:
            meta = json.loads(Path(path).read_text(encoding="utf-8")).get("meta", {}) or {}
        except (OSError, ValueError, AttributeError):
            meta = {}
    return {"model": str(meta.get("model") or "")[:60], "engine": str(meta.get("engine") or "")[:20],
            "map": str(meta.get("map") or getattr(j, "map", "") or "")[:30]}


def _group(votes: list[dict], key) -> list[dict]:
    g: dict[str, dict] = {}
    for v in votes:
        k = key(v)
        if not k:
            continue
        x = g.setdefault(k, {"name": k, "up": 0, "down": 0})
        x[v["vote"]] += 1
    for x in g.values():
        n = x["up"] + x["down"]
        x["n"], x["pct"] = n, round(x["up"] / n * 100) if n else None
    return sorted(g.values(), key=lambda x: (-x["n"], x["name"]))


def _monday(d: datetime.date) -> datetime.date:
    return d - datetime.timedelta(days=d.weekday())


def summary(votes: list[dict], today: datetime.date | None = None) -> dict:
    """-> {"up", "down", "n", "pct", "weeks": [{start, up, down, pct}], "who", "why", "model", "map", "weak", "latest"}."""
    today = today or datetime.date.today()
    up = sum(v["vote"] == "up" for v in votes)
    down = sum(v["vote"] == "down" for v in votes)
    n = up + down
    start = _monday(today) - datetime.timedelta(weeks=WEEKS - 1)
    weeks = []
    for i in range(WEEKS):
        a = start + datetime.timedelta(weeks=i)
        b = a + datetime.timedelta(weeks=1)
        vs = [v for v in votes if isinstance(v.get("t"), (int, float))
              and a <= datetime.date.fromtimestamp(v["t"]) < b]
        u, d = sum(v["vote"] == "up" for v in vs), sum(v["vote"] == "down" for v in vs)
        weeks.append({"start": a.isoformat(), "up": u, "down": d, "pct": round(u / (u + d) * 100) if u + d else None})
    downs = [v for v in votes if v["vote"] == "down"]
    why = _group(downs, lambda v: WHY.get(v.get("why") or "", "No reason given"))
    for x in why:
        x["share"] = round(x["n"] / len(downs) * 100) if downs else 0
    who = _group(votes, lambda v: WHO.get(v.get("who") or "", ""))
    model = _group(votes, lambda v: v.get("model") or "")
    maps = _group(votes, lambda v: v.get("map") or "")
    weak = sorted([{**x, "what": w} for w, xs in (("kind", who), ("model", model), ("map", maps)) for x in xs
                   if x["n"] >= MIN_GROUP and x["pct"] is not None], key=lambda x: (x["pct"], -x["n"]))
    latest = sorted(downs, key=lambda v: v.get("t") or 0, reverse=True)[:8]
    return {"up": up, "down": down, "n": n, "pct": round(up / n * 100) if n else None, "weeks": weeks, "who": who,
            "why": why, "model": model, "map": maps, "weak": weak[:3] if len(weak) > 1 else [],
            "latest": [{"text": v.get("text", ""), "why": WHY.get(v.get("why") or "", ""), "job": v.get("job", ""),
                        "round": v.get("round"), "t": v.get("t"), "player": v.get("player", "")} for v in latest]}
