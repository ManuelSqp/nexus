"""5.67: the comms drill (Team › Comms › Drill). Pick a round of one of your team's matches, watch it (in the replay
when there is one, or just from the round's kill list) and call it out loud as you would in game: the browser writes
down what you say (or you type it). Nexus then checks your calls against where the enemies really were at each kill
of that round (from the match data's player positions): the spots you called, the ones you missed, and callouts you
said where nobody was.

Plain data, no model: the transcript is matched word by word against the map's callout names."""
from __future__ import annotations

import re
import unicodedata

GENERIC = {"main", "site", "lobby", "link", "mid", "heaven", "hell", "spawn", "top", "bottom", "back", "short", "long",
           "window", "door", "garage", "tree", "pit", "stairs", "ramp", "hall", "elbow"}
SPOKEN = {"a": "a", "ay": "a", "eh": "a", "b": "b", "be": "b", "bee": "b", "c": "c", "see": "c", "sea": "c"}
MAX_TEXT = 4000


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return " " + " ".join(SPOKEN.get(w, w) for w in re.findall(r"[a-z0-9]+", s)) + " "


def spots(match, rnd, team: str, callout_at) -> list[dict]:
    """Where the enemies were at the kills of a round, in order: [{t (s), label, region, site, n (times seen)}].
    callout_at(x, y) -> a maps.Callout or None."""
    out: dict[str, dict] = {}
    for k in sorted(rnd.kills or [], key=lambda k: k.t_round_ms):
        seen = [(pl.x, pl.y) for pl in (k.player_locations or []) if pl.team != team]
        if k.victim_team != team:
            seen.append((k.victim_x, k.victim_y))
        for x, y in seen:
            c = callout_at(x, y)
            if c is None or c.region.lower() == "spawn":
                continue
            s = out.setdefault(c.label, {"t": round(k.t_round_ms / 1000, 1), "label": c.label, "region": c.region,
                                         "site": c.super_region if c.super_region in ("A", "B", "C") else "", "n": 0})
            s["n"] += 1
    return sorted(out.values(), key=lambda s: s["t"])


def _said(words: str, label: str, region: str, site: str) -> bool:
    lab, reg = _norm(label), _norm(region)
    if lab in words:
        return True
    if site and f" {site.lower()}{reg}" in words:           # "b main" said as "b main", "a heaven"
        return True
    return reg.strip() not in GENERIC and reg in words


def check(text: str, found: list[dict], all_callouts: list) -> dict:
    """{called: [spot], missed: [spot], extra: [label], score: 0-100, words}. all_callouts: the map's callouts, for
    the ones said where nobody was."""
    words = _norm((text or "")[:MAX_TEXT])
    called = [s for s in found if _said(words, s["label"], s["region"], s["site"])]
    missed = [s for s in found if s not in called]
    hit = {s["label"] for s in found}
    extra = []
    for c in all_callouts:
        site = c.super_region if c.super_region in ("A", "B", "C") else ""
        if c.label not in hit and c.label not in extra and c.region.lower() != "spawn" and _said(words, c.label, c.region, site):
            extra.append(c.label)
    score = round(100 * len(called) / len(found)) if found else 0
    return {"called": called, "missed": missed, "extra": extra[:10], "score": score, "words": len(words.split())}
