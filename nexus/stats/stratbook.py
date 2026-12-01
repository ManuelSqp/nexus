"""4.96: more out of the strat book.

  kinds        what a strat is: on attack an execute, a default, a fake, a post-plant; on defense a setup, a
               retake, a stack; anti-eco on both. Set per strat (else guessed from its name and side); the strat
               book filters by it and counts each map's defaults, executes and retakes.
  jobs         per agent on the board, one line: what that player does ("Sova: recon A main at 1:30, then trade").
  quiz         before a match everyone answers "A Split, Sova: what's your job?" from the jobs (four choices), and
               the team sees who knows the strats.
  retakes      a retake board per site of a map to start from (the site, the steps: info, utility, entry, trade),
               for the team to fill in.
  call cards   every strat of a map on one page: its call per step and the jobs, to print or keep on the phone.
  strat of the week  one strat to drill this week (picked by the team, or suggested: on this week's map, the one
               with the fewest reviewed rounds), on the strat book and the practice plan."""
from __future__ import annotations

import random
import re

KINDS = {"execute": "Execute", "default": "Default", "fake": "Fake", "postplant": "Post-plant",
         "setup": "Setup", "retake": "Retake", "stack": "Stack", "antieco": "Anti-eco"}
SIDE_KINDS = {"attack": ["execute", "default", "fake", "postplant", "antieco"],
              "defense": ["setup", "retake", "stack", "antieco"]}
WORDS = [("retake", r"retake"), ("postplant", r"post[- ]?plant|after (the )?plant"), ("fake", r"\bfake"),
         ("default", r"default|\bslow\b|spread"), ("stack", r"\bstack"), ("antieco", r"anti[- ]?eco|\beco\b")]
MAX_JOBS = 10
RETAKE_STEPS = [("Info", "Who's where? Recon, drone, sound. Nobody peeks alone."),
                ("Utility", "Smokes on their post-plant spots, flash the entry, mollies on the spike when it's safe."),
                ("Entry", "Go in together on one call, trade every fight."),
                ("Defuse", "Who taps, who stick-defuses, who holds the last angle.")]


def kind_of(data: dict | None, name: str, side: str) -> tuple[str, bool]:
    """(kind, set by hand?)"""
    k = (data or {}).get("kind")
    if k in KINDS and k in SIDE_KINDS.get(side, KINDS):
        return k, True
    low = (name or "").lower()
    for kind, rx in WORDS:
        if kind in SIDE_KINDS.get(side, []) and re.search(rx, low):
            return kind, False
    return ("execute" if side == "attack" else "setup"), False


def agents_on(data: dict | None) -> list[str]:
    """The agents placed on a board (any step), in order of first appearance."""
    out = []
    for st in (data or {}).get("steps") or []:
        for it in st.get("items") or []:
            if it.get("t") == "agent" and it.get("a") and it["a"] not in out:
                out.append(it["a"])
    return out


def clean_jobs(raw, agents: list[str] | None = None) -> dict:
    """{agent: one line} (only agents on the board when agents is given; up to 10, 160 characters each)."""
    out = {}
    if not isinstance(raw, dict):
        return out
    for a, txt in raw.items():
        a = str(a)[:40]
        txt = " ".join(str(txt or "").split())[:160]
        if txt and (agents is None or a in agents) and len(out) < MAX_JOBS:
            out[a] = txt
    return out


def quiz(strats: list[dict], n: int = 10, rng: random.Random | None = None) -> list[dict]:
    """strats: [{id, name, map, side, data}]. -> [{sid, strat, map, agent, options: [4 texts], answer}]: per strat
    with two or more jobs, one question per agent (the others' jobs as the wrong answers, the map's other strats'
    jobs when there aren't three)."""
    rng = rng or random.Random()
    by_map: dict[str, list[str]] = {}
    for s in strats:
        for txt in ((s.get("data") or {}).get("jobs") or {}).values():
            by_map.setdefault(s["map"], []).append(txt)
    qs = []
    for s in strats:
        jobs = clean_jobs((s.get("data") or {}).get("jobs"))
        if len(jobs) < 2:
            continue
        for agent, right in jobs.items():
            wrong = [t for a, t in jobs.items() if a != agent and t != right]
            more = [t for t in by_map.get(s["map"], []) if t != right and t not in wrong]
            rng.shuffle(more)
            wrong = (wrong + more)[:3]
            if len(wrong) < 1:
                continue
            opts = wrong + [right]
            rng.shuffle(opts)
            qs.append({"sid": s["id"], "strat": s["name"], "map": s["map"], "side": s.get("side", ""), "agent": agent,
                       "options": opts, "answer": opts.index(right)})
    rng.shuffle(qs)
    return qs[:n]


def quiz_board(results: dict, names: dict) -> list[dict]:
    """results: {uid: {sid: [right, asked]}} -> [{name, right, asked, pct}] best first."""
    out = []
    for uid, by in (results or {}).items():
        r = sum(v[0] for v in by.values() if isinstance(v, list) and len(v) == 2)
        a = sum(v[1] for v in by.values() if isinstance(v, list) and len(v) == 2)
        if a:
            out.append({"name": names.get(str(uid), "?"), "right": r, "asked": a, "pct": round(100 * r / a)})
    return sorted(out, key=lambda x: (-x["pct"], -x["asked"]))


def retake_boards(map_name: str, sites: dict) -> list[dict]:
    """sites: {"A": (u, v), ...} the centres of the sites on the minimap (0..1). -> [{name, side, data}]"""
    out = []
    for site in sorted(k for k in sites if k in ("A", "B", "C")):
        u, v = sites[site]
        steps = [{"name": name, "call": call, "items": [{"t": "text", "id": f"rt{site}{i}", "x": u, "y": v,
                                                           "s": f"{site} site"}]}
                 for i, (name, call) in enumerate(RETAKE_STEPS)]
        out.append({"name": f"{site} retake", "side": "defense",
                    "data": {"steps": steps, "notes": f"Retake {site} on {map_name}: who comes from where, which utility, "
                                                      f"the call to go in.", "kind": "retake"}})
    return out


def card(s: dict) -> dict:
    data = s.get("data") or {}
    kind, _ = kind_of(data, s["name"], s["side"])
    calls = [{"step": st.get("name") or f"Step {i + 1}", "call": st.get("call") or ""}
             for i, st in enumerate(data.get("steps") or []) if st.get("call")]
    return {"id": s["id"], "name": s["name"], "side": s["side"], "kind": KINDS[kind], "calls": calls,
            "jobs": clean_jobs(data.get("jobs")), "notes": (data.get("notes") or "").strip()[:400]}


def week_pick(strats: list[dict], rates: dict, map_name: str | None) -> dict | None:
    """The strat to drill this week when the team hasn't picked one: on the week's map (else any), an execute,
    default or retake with the fewest reviewed rounds."""
    pool = [s for s in strats if not map_name or s["map"] == map_name]
    pool = [s for s in pool if kind_of(s.get("data"), s["name"], s["side"])[0] in ("execute", "default", "retake")] or pool
    if not pool:
        return None
    return min(pool, key=lambda s: ((rates.get(s["id"]) or {}).get("ran", 0), s["name"].lower()))
