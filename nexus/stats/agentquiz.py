"""5.3: which agent suits you. After the role quiz: questions about how you like to play an agent (going in, moving,
helping, info, holding, smokes, lineups, aim…), put together with your role and your games.

Every agent has a profile of traits (TRAITS, 0-3). Every answer leans towards some traits; several ticked answers
share the question's points like in the role quiz. An agent's quiz score is how well its traits match what the
answers asked for, 0-100 against the best agent. The result: per agent role (Duelist, Initiator, Controller,
Sentinel) the best agents, limited to the roles you play (the team's Main / Also, else the role quiz's top role),
with your games on each. Agents Nexus has no profile for yet (new ones) are listed without a quiz score."""
from __future__ import annotations

import random
import secrets

from . import roles as agent_roles
from .rolequiz import picks

T = ["aggro", "move", "self_util", "team_util", "info", "hold", "smokes_far", "walls", "lineups", "aim", "simple",
     "sustain", "op", "lurk", "postplant", "flash"]

TRAITS: dict[str, dict[str, int]] = {
    # duelists
    "Jett": {"aggro": 3, "move": 3, "aim": 3, "op": 3, "self_util": 2},
    "Raze": {"aggro": 3, "move": 2, "self_util": 3, "postplant": 1, "aim": 1},
    "Reyna": {"aggro": 2, "aim": 3, "self_util": 2, "sustain": 2, "simple": 2, "flash": 1},
    "Phoenix": {"aggro": 2, "self_util": 2, "flash": 2, "sustain": 2, "simple": 3, "aim": 1},
    "Neon": {"aggro": 3, "move": 3, "aim": 2, "self_util": 1},
    "Yoru": {"aggro": 1, "lurk": 3, "self_util": 2, "flash": 2, "move": 2},
    "Iso": {"aggro": 2, "aim": 3, "self_util": 2},
    "Waylay": {"aggro": 3, "move": 3, "self_util": 2, "aim": 2},
    # initiators
    "Sova": {"info": 3, "lineups": 3, "team_util": 2, "postplant": 2, "hold": 1},
    "Breach": {"team_util": 3, "flash": 2, "aggro": 1, "info": 1},
    "Skye": {"team_util": 3, "flash": 3, "info": 2, "sustain": 2},
    "KAY/O": {"team_util": 2, "flash": 3, "info": 1, "aggro": 1, "simple": 2},
    "Fade": {"info": 3, "team_util": 2, "lurk": 1, "hold": 1},
    "Gekko": {"team_util": 2, "flash": 2, "info": 1, "simple": 3, "postplant": 1},
    "Tejo": {"info": 2, "team_util": 2, "postplant": 3, "lineups": 1},
    # controllers
    "Brimstone": {"smokes_far": 3, "postplant": 3, "team_util": 2, "simple": 3},
    "Omen": {"smokes_far": 3, "lurk": 3, "move": 2, "flash": 1, "self_util": 1},
    "Viper": {"walls": 3, "lineups": 3, "postplant": 3, "hold": 2},
    "Astra": {"smokes_far": 3, "team_util": 2, "lineups": 1, "hold": 1},
    "Harbor": {"walls": 3, "team_util": 2, "aggro": 1, "simple": 2},
    "Clove": {"smokes_far": 2, "aggro": 2, "sustain": 2, "self_util": 1, "simple": 2},
    # 5.3.1, from the guides at his release (March 2026): smokes placed from a map targeter, M-Pulse (concuss or
    # heal teammates), Harmonize (a combat stim for himself and a teammate), Bassquake (knockback, deafen, slow)
    "Miks": {"smokes_far": 3, "team_util": 3, "sustain": 2, "flash": 1, "aggro": 1},
    # sentinels
    "Killjoy": {"hold": 3, "info": 2, "lineups": 1, "postplant": 2, "simple": 2},
    "Cypher": {"hold": 3, "info": 3, "lurk": 2, "lineups": 1},
    "Sage": {"hold": 2, "sustain": 3, "walls": 1, "team_util": 2, "simple": 3},
    "Chamber": {"op": 3, "aim": 3, "hold": 2, "move": 1, "self_util": 1},
    "Deadlock": {"hold": 3, "info": 1, "team_util": 1, "simple": 2},
    "Vyse": {"hold": 3, "flash": 1, "info": 1, "lurk": 1},
    "Veto": {"hold": 3, "team_util": 1, "info": 1},
}

QUESTIONS = [
    {"id": "first", "q": "When the round starts, your agent should…",
     "a": [("get me into the site first", {"aggro": 3, "move": 1}), ("give the team info before anyone goes", {"info": 3}),
           ("block their view so we can walk in", {"smokes_far": 2, "walls": 2}), ("lock down my site so I can play alone", {"hold": 3})]},
    {"id": "move", "q": "Moving fast — dashing, jumping, sliding — is…",
     "a": [("the best part of the game", {"move": 3, "aggro": 1}), ("nice to escape after a kill", {"move": 2, "self_util": 1}),
           ("not my thing, I play from good spots", {"hold": 2, "lineups": 1}), ("only useful to get behind them", {"lurk": 2, "move": 1})]},
    {"id": "util_for", "q": "Your utility is mostly for…",
     "a": [("my own fights", {"self_util": 3}), ("my teammates' fights", {"team_util": 3}), ("knowing where they are", {"info": 3}),
           ("stopping them from walking in", {"hold": 2, "walls": 1})]},
    {"id": "smokes", "q": "Smokes: how do you like to place them?",
     "a": [("from anywhere on the map, top-down", {"smokes_far": 3}), ("one long wall that splits the site", {"walls": 3}),
           ("I'd rather not be the one smoking", {"aggro": 1, "info": 1, "hold": 1}), ("one smoke for myself, then fight", {"self_util": 2, "aggro": 1})]},
    {"id": "lineups", "q": "Learning lineups (arrows, mollies from far away) sounds…",
     "a": [("great, I love lineups", {"lineups": 3, "postplant": 1}), ("okay for a few key ones", {"lineups": 1, "simple": 1}),
           ("boring, I want to aim", {"aim": 3}), ("I want utility that works without lineups", {"simple": 3})]},
    {"id": "flash", "q": "Flashes are…",
     "a": [("for me, flash and go in", {"flash": 2, "self_util": 2, "aggro": 1}), ("for my teammates, I flash for them", {"flash": 2, "team_util": 2}),
           ("not needed, I clear with info or traps", {"info": 2, "hold": 1}), ("hard to use well, I'd skip them", {"simple": 2})]},
    {"id": "heal", "q": "Healing or bringing someone back…",
     "a": [("I'd love that on my agent", {"sustain": 3, "team_util": 1}), ("healing myself is enough", {"sustain": 2, "self_util": 1}),
           ("don't care", {"aim": 1, "aggro": 1}), ("rather more info or traps", {"info": 1, "hold": 2})]},
    {"id": "op", "q": "The Operator…",
     "a": [("I want an agent that's great with it", {"op": 3, "aim": 1}), ("sometimes, on eco or a long map", {"op": 1, "aim": 1}),
           ("not for me", {"team_util": 1, "aggro": 1}), ("only from a held angle with traps", {"op": 1, "hold": 2})]},
    {"id": "alone", "q": "Playing alone, far from the team, you want your agent to…",
     "a": [("watch the flank for me", {"hold": 2, "info": 2}), ("let me teleport or sneak behind them", {"lurk": 3, "move": 1}),
           ("I don't play alone", {"team_util": 2, "aggro": 1}), ("hold a whole site with traps", {"hold": 3})]},
    {"id": "postplant", "q": "After the plant, you want to…",
     "a": [("stop the defuse with mollies or arrows from far", {"postplant": 3, "lineups": 1}), ("hold a cross with my rifle", {"aim": 2, "hold": 1}),
           ("smoke the spike and play off it", {"smokes_far": 2, "postplant": 1}), ("hunt them before they defuse", {"aggro": 2, "lurk": 1})]},
    {"id": "info_kind", "q": "Information you like to get…",
     "a": [("by scanning: drones, arrows, a dog", {"info": 3, "team_util": 1}), ("by cameras and tripwires that tell me", {"info": 2, "hold": 2}),
           ("by peeking and seeing", {"aggro": 2, "aim": 1}), ("from my teammates", {"simple": 1, "team_util": 1})]},
    {"id": "complex", "q": "A new agent: how complicated may it be?",
     "a": [("simple: few buttons, clear jobs", {"simple": 3}), ("medium, I'll learn it", {"simple": 1}),
           ("complex is fine, more tools", {"lineups": 2, "smokes_far": 1}), ("whatever lets me aim the most", {"aim": 3})]},
    {"id": "duel", "q": "In a 1v1 you win with…",
     "a": [("pure aim", {"aim": 3}), ("my ability first (dash, flash, smoke)", {"self_util": 3, "move": 1}),
           ("being where they don't look", {"lurk": 3}), ("my traps doing half the work", {"hold": 3})]},
    {"id": "team", "q": "What does your team need most from your agent?",
     "a": [("kills and space", {"aggro": 3}), ("utility that makes their fights easy", {"team_util": 3, "flash": 1}),
           ("smokes every round", {"smokes_far": 2, "walls": 1}), ("a site that doesn't fall", {"hold": 3})]},
]
BY_ID = {q["id"]: q for q in QUESTIONS}


def new_seed() -> str:
    return secrets.token_hex(6)


def order(seed: str) -> list[str]:
    """The questions of a run, in a shuffled order."""
    ids = [q["id"] for q in QUESTIONS]
    random.Random(seed).shuffle(ids)
    return ids


def next_question(answers: dict, seed: str) -> dict | None:
    return next((BY_ID[i] for i in order(seed) if i not in answers), None)


def options(q: dict, seed: str) -> list[tuple[int, str]]:
    idx = list(range(len(q["a"])))
    random.Random(f"{seed}:{q['id']}").shuffle(idx)
    return [(i, q["a"][i][0]) for i in idx]


def wants(answers: dict) -> dict[str, float]:
    """How much the answers ask for each trait (several ticks share a question's points)."""
    out = {t: 0.0 for t in T}
    for qid, v in answers.items():
        q = BY_ID.get(qid)
        ps = picks(v, len(q["a"])) if q else []
        for i in ps:
            for t, w in q["a"][i][1].items():
                out[t] += w / len(ps)
    return out


def scores(answers: dict) -> dict[str, int]:
    """0-100 per profiled agent: its traits against what the answers asked for, the best agent = 100."""
    w = wants(answers)
    raw = {}
    for a, tr in TRAITS.items():
        size = sum(v * v for v in tr.values()) ** 0.5 or 1.0
        raw[a] = sum(w[t] * v for t, v in tr.items()) / size        # long trait lists don't win by length
    top = max(raw.values()) if raw else 0
    return {a: round(100 * v / top) if top > 0 else 0 for a, v in raw.items()}


def why(agent: str, answers: dict, n: int = 2) -> list[str]:
    """The traits that made this agent fit, in words."""
    w = wants(answers)
    tr = TRAITS.get(agent, {})
    best = sorted(tr, key=lambda t: -(w[t] * tr[t]))[:n]
    return [WORDS[t] for t in best if w[t] > 0]


WORDS = {"aggro": "goes in first", "move": "moves fast", "self_util": "utility for its own fights",
         "team_util": "utility for the team", "info": "gathers info", "hold": "holds a site", "smokes_far": "smokes from far",
         "walls": "walls", "lineups": "lineups", "aim": "aim decides", "simple": "easy to learn", "sustain": "heals",
         "op": "good with the Operator", "lurk": "lurks and flanks", "postplant": "strong after the plant", "flash": "flashes"}


def result(answers: dict, classes: list[str] | None, games: dict[str, dict] | None) -> dict:
    """classes: the agent roles to show (others are left out); games: agent -> {n, wr}. -> {by_class, top, ...}"""
    sc = scores(answers)
    games = games or {}
    shown = classes or list(agent_roles.ROLES)
    by_class = {}
    for c in shown:
        agents = [a for a in agent_roles.all_agents() if agent_roles.role_of(a) == c]
        rows = []
        for a in agents:
            g = games.get(a) or {}
            comfort = min(1.0, (g.get("n") or 0) / 20)
            q = sc.get(a)
            total = None if q is None else round(0.8 * q + 20 * comfort)
            rows.append({"agent": a, "quiz": q, "games": g.get("n") or 0, "wr": g.get("wr"), "score": total,
                         "why": why(a, answers) if a in TRAITS else [], "new": a not in TRAITS})
        rows.sort(key=lambda r: (r["score"] is None, -(r["score"] or 0), r["agent"]))
        by_class[c] = rows
    flat = [r for rs in by_class.values() for r in rs if r["score"] is not None]
    flat.sort(key=lambda r: -r["score"])
    return {"by_class": by_class, "top": flat[0]["agent"] if flat else None, "top3": [r["agent"] for r in flat[:3]],
            "classes": shown, "answered": len(answers), "of": len(QUESTIONS)}


def coach_question(res: dict, role: str | None) -> str:
    who = f" as {role}" if role else ""
    return (f"I did the agent quiz{who}. It suggests {', '.join(res['top3'])}. Which one should I learn first, "
            "what are its key abilities to practise, and how do I start on it?")[:600]
