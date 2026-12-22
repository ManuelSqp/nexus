"""5.149.0: open questions about your strats, so they're answered before match day and not in round 3.

Two kinds, per map: what the strat book doesn't answer yet (found here: no call, agents without a job, a board with one
step, agents your comp doesn't play, no retake or default on the map), and what anyone in the team asks ("who smokes mid
if Omen is dead?"), with the answer next to it. "Not needed" hides one of the first kind."""
from __future__ import annotations

from . import stratbook as sbk

MAX_ASKED = 60
MAX_LEN = 240
WANT = {"attack": ["default", "execute"], "defense": ["setup", "retake"]}       # what every map should have
MISSING = {"default": "No default on attack yet: where does everyone go in the first 20 seconds?",
           "execute": "No execute yet: how do you get onto a site together?",
           "setup": "No setup on defense yet: who stands where at the start?",
           "retake": "No retake yet: who goes in first, and who defuses?"}


def _join(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def found(strats: list[dict], map_name: str, comp: list[str] | None = None) -> list[dict]:
    """strats: this map's boards [{id, name, side, data}] (drafts against opponents left out); comp: the agents you play
    there. -> [{"key", "sid", "strat", "parts": [(kind, text)]}]; kind "name" isn't translated."""
    out: list[dict] = []
    have: dict[str, set] = {"attack": set(), "defense": set()}
    for s in strats:
        data = s.get("data") or {}
        if (data.get("prep") or {}).get("auto") or s["map"] != map_name:
            continue
        have.setdefault(s["side"], set()).add(sbk.kind_of(data, s["name"], s["side"])[0])
        steps = data.get("steps") or []
        agents, jobs = sbk.agents_on(data), sbk.clean_jobs(data.get("jobs"))
        q = lambda key, *parts, s=s: out.append({"key": f"{s['id']}:{key}", "sid": s["id"], "strat": s["name"], "parts": list(parts)})  # noqa: E731
        if not agents:
            q("empty", ("text", "Nobody is on the board yet: who plays it, and from where?"))
            continue
        if not any((st.get("call") or "").strip() for st in steps):
            q("call", ("text", "No call yet: what does the caller say when it starts?"))
        no_job = [a for a in agents if a not in jobs]
        if len(no_job) == len(agents):
            q("jobs", ("text", "Nobody has a job yet: what does each of you do?"))
        elif no_job:
            q("jobs", ("text", "No job yet for"), ("name", _join(no_job)))
        if len(steps) < 2 and s["side"] == "attack":
            q("steps", ("text", "Only one step: what happens after the plant, or when it fails?"))
        if comp and len(comp) >= 5:
            other = [a for a in agents if a not in comp]
            if other:
                q("comp", ("text", "Your comp here doesn't play"), ("name", _join(other)), ("text", "who takes over?"))
    for side, kinds in WANT.items():
        for k in kinds:
            if k not in have.get(side, set()):
                out.append({"key": f"{map_name}:{k}", "sid": None, "strat": "", "parts": [("text", MISSING[k])]})
    return out


def view(strats: list[dict], map_name: str, stored: dict, comp: list[str] | None = None) -> dict:
    """stored: {"asked": [...], "skip": [keys]}. -> {"found", "skipped", "asked" (open first), "open", "answered"}."""
    skip = set(stored.get("skip") or [])
    fs = found(strats, map_name, comp)
    asked = [x for x in stored.get("asked") or [] if x.get("map") == map_name]
    open_ = [x for x in asked if not x.get("answer")]
    return {"found": [x for x in fs if x["key"] not in skip], "skipped": sum(x["key"] in skip for x in fs),
            "asked": open_ + sorted((x for x in asked if x.get("answer")), key=lambda x: -(x.get("answered_at") or 0)),
            "open": len(open_) + sum(x["key"] not in skip for x in fs), "answered": len(asked) - len(open_)}
