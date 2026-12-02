"""5.3: which agent suits you. After the role quiz: questions about how you like to play an agent (going in, moving,
helping, info, holding, smokes, lineups, aim…), put together with your role and your games.

5.3.2: concrete situations instead of general ones, and questions for each agent role (a controller gets asked
about smokes, a sentinel about setups). TOTAL of them per run: the broad ones first, then the ones that best tell
apart the agents leading so far, among the agent roles he plays.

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
     "sustain", "op", "lurk", "postplant", "flash", "deny"]

TRAITS: dict[str, dict[str, int]] = {
    # duelists
    "Jett": {"aggro": 3, "move": 3, "aim": 3, "op": 3, "self_util": 2},
    "Raze": {"aggro": 3, "move": 2, "self_util": 3, "postplant": 1, "aim": 1, "deny": 1},
    "Reyna": {"aggro": 2, "aim": 3, "self_util": 2, "sustain": 2, "simple": 2, "flash": 1},
    "Phoenix": {"aggro": 2, "self_util": 2, "flash": 2, "sustain": 2, "simple": 3, "aim": 1, "deny": 1},
    "Neon": {"aggro": 3, "move": 3, "aim": 2, "self_util": 1},
    "Yoru": {"aggro": 1, "lurk": 3, "self_util": 2, "flash": 2, "move": 2},
    "Iso": {"aggro": 2, "aim": 3, "self_util": 2},
    "Waylay": {"aggro": 3, "move": 3, "self_util": 2, "aim": 2},
    # initiators
    "Sova": {"info": 3, "lineups": 3, "team_util": 2, "postplant": 2, "hold": 1},
    "Breach": {"team_util": 3, "flash": 2, "aggro": 1, "info": 1, "deny": 1},
    "Skye": {"team_util": 3, "flash": 3, "info": 2, "sustain": 2},
    "KAY/O": {"team_util": 2, "flash": 3, "info": 1, "aggro": 1, "simple": 2, "deny": 1},
    "Fade": {"info": 3, "team_util": 2, "lurk": 1, "hold": 1},
    "Gekko": {"team_util": 2, "flash": 2, "info": 1, "simple": 3, "postplant": 1, "deny": 1},
    "Tejo": {"info": 2, "team_util": 2, "postplant": 3, "lineups": 1, "deny": 2},
    # controllers
    "Brimstone": {"smokes_far": 3, "postplant": 3, "team_util": 2, "simple": 3, "deny": 2},
    "Omen": {"smokes_far": 3, "lurk": 3, "move": 2, "flash": 1, "self_util": 1},
    "Viper": {"walls": 3, "lineups": 3, "postplant": 3, "hold": 2, "deny": 3},
    "Astra": {"smokes_far": 3, "team_util": 2, "lineups": 1, "hold": 1, "deny": 2},
    "Harbor": {"walls": 3, "team_util": 2, "aggro": 1, "simple": 2, "deny": 1},
    "Clove": {"smokes_far": 2, "aggro": 2, "sustain": 2, "self_util": 1, "simple": 2},
    # 5.3.1, from the guides at his release (March 2026): smokes placed from a map targeter, M-Pulse (concuss or
    # heal teammates), Harmonize (a combat stim for himself and a teammate), Bassquake (knockback, deafen, slow)
    "Miks": {"smokes_far": 3, "team_util": 3, "sustain": 2, "flash": 1, "aggro": 1, "deny": 2},
    # sentinels
    "Killjoy": {"hold": 3, "info": 2, "lineups": 1, "postplant": 2, "simple": 2, "deny": 2},
    "Cypher": {"hold": 3, "info": 3, "lurk": 2, "lineups": 1},
    "Sage": {"hold": 2, "sustain": 3, "walls": 1, "team_util": 2, "simple": 3, "deny": 2},
    "Chamber": {"op": 3, "aim": 3, "hold": 2, "move": 1, "self_util": 1},
    "Deadlock": {"hold": 3, "info": 1, "team_util": 1, "simple": 2, "deny": 2},
    "Vyse": {"hold": 3, "flash": 1, "info": 1, "lurk": 1, "deny": 2},
    "Veto": {"hold": 3, "team_util": 1, "info": 1, "deny": 2},
}

G = None   # a question for every agent role
QUESTIONS = [
    # ---- for everyone
    {"id": "first", "for": G, "q": "The round starts. What do you want your agent to do first?",
     "a": [("get me into the site before anyone else", {"aggro": 3, "move": 1}), ("tell the team where they are", {"info": 3}),
           ("take their vision away so we can walk in", {"smokes_far": 2, "walls": 2}), ("lock my area so nobody walks through it", {"hold": 3, "deny": 1})]},
    {"id": "team", "for": G, "q": "What should your team be able to count on from you every round?",
     "a": [("the first kill or at least the space", {"aggro": 3}), ("utility that makes their fights easy", {"team_util": 3, "flash": 1}),
           ("smokes, on time", {"smokes_far": 2, "walls": 1}), ("a site or flank that doesn't fall", {"hold": 3})]},
    {"id": "duel", "for": G, "q": "You win most of your 1v1s with…",
     "a": [("pure aim", {"aim": 3}), ("an ability first: dash, flash, smoke", {"self_util": 3, "move": 1}),
           ("being where they don't look", {"lurk": 3}), ("my utility doing half the work: a trap, a slow, a stun", {"hold": 2, "deny": 2})]},
    {"id": "complex", "for": G, "q": "A new agent: how much may it ask of you?",
     "a": [("few buttons, clear jobs", {"simple": 3}), ("a few key lineups are fine", {"lineups": 2}),
           ("lots of tools, I like to master them", {"lineups": 2, "smokes_far": 1, "info": 1}), ("as little as possible, I want to aim", {"aim": 3})]},
    {"id": "clutch", "for": G, "q": "Last alive, 1v2. Your favourite way to win it…",
     "a": [("sneak, teleport or fake, they never know where I am", {"lurk": 3}), ("stall them with utility until time runs out", {"deny": 2, "hold": 1, "postplant": 1}),
           ("take both duels, aim decides", {"aim": 3}), ("find them with a gadget, then go", {"info": 2, "self_util": 1})]},
    {"id": "retake", "for": G, "q": "Retake. What does your agent bring?",
     "a": [("flashes or stuns that clear the site", {"flash": 2, "team_util": 2}), ("a heal or revive when it goes wrong", {"sustain": 3}),
           ("a smoke or wall that cuts off half the site", {"walls": 2, "smokes_far": 1}), ("a dash in, first one through", {"move": 2, "aggro": 2})]},
    {"id": "postplant", "for": G, "q": "Spike is down, you're on the attacking side. You want to…",
     "a": [("hit the spike with a molly or arrow from far", {"postplant": 3, "lineups": 2}), ("hold a cross angle with my rifle", {"aim": 2, "hold": 1}),
           ("slow, stun or block the defuser", {"deny": 3}), ("be far away and hunt them", {"lurk": 2, "aggro": 1})]},
    {"id": "eco", "for": G, "q": "Eco round, pistols only. Your agent's abilities should…",
     "a": [("win me a fight on their own", {"self_util": 3, "aggro": 1}), ("hold an area for free all round", {"hold": 2, "deny": 1}),
           ("give info so the team knows when to strike", {"info": 3}), ("let the team walk in together", {"team_util": 2, "smokes_far": 1})]},
    {"id": "heal", "for": G, "q": "Healing, revives or buffs on your agent…",
     "a": [("yes, I like keeping my team alive", {"sustain": 3, "team_util": 1}), ("healing myself is enough", {"sustain": 2, "self_util": 1}),
           ("don't need it", {"aim": 1, "aggro": 1}), ("rather more info or traps", {"info": 1, "hold": 2})]},
    {"id": "op", "for": G, "q": "The Operator and you…",
     "a": [("I want an agent built for it", {"op": 3, "aim": 1}), ("sometimes, on a long map", {"op": 1, "aim": 1}),
           ("never, I want to be close", {"aggro": 2, "team_util": 1}), ("only with a trap or an escape behind me", {"op": 2, "hold": 1, "move": 1})]},
    # ---- duelists
    {"id": "d_entry", "for": ["Duelist"], "q": "Going into a site you'd most like to…",
     "a": [("dash or jump past the first angle", {"move": 3, "aggro": 2}), ("blind them and swing", {"flash": 3, "self_util": 1}),
           ("clear corners with explosives", {"aggro": 2, "self_util": 2, "deny": 1}), ("teleport behind them", {"lurk": 3})]},
    {"id": "d_after", "for": ["Duelist"], "q": "You got the opening kill. Now you want to…",
     "a": [("dash away to safety", {"move": 3}), ("heal up and keep fighting", {"sustain": 3}),
           ("isolate the next one in a fair duel", {"aim": 2, "self_util": 2}), ("keep running at them", {"aggro": 3})]},
    {"id": "d_ult", "for": ["Duelist"], "q": "Your ideal duelist ultimate…",
     "a": [("a deadly weapon in my hand", {"aim": 3}), ("a second life", {"sustain": 2, "aggro": 1}),
           ("a huge explosion", {"aggro": 2, "deny": 2}), ("going invisible past them", {"lurk": 3})]},
    # ---- initiators
    {"id": "i_before", "for": ["Initiator"], "q": "Before the team hits, you'd rather…",
     "a": [("scan the site with an arrow or drone", {"info": 3, "lineups": 1}), ("flash the angles for the entry", {"flash": 3, "team_util": 2}),
           ("stun the corners through the wall", {"deny": 2, "team_util": 2}), ("send a pet that clears ahead and comes back", {"info": 1, "simple": 3})]},
    {"id": "i_found", "for": ["Initiator"], "q": "Your recon shows two on site. You…",
     "a": [("call it, the duelist goes", {"team_util": 2, "info": 1}), ("go take the fight myself", {"aggro": 2}),
           ("follow up with a stun or flash right away", {"flash": 2, "deny": 1, "team_util": 1}), ("wait and play the rotation", {"lurk": 1, "hold": 1})]},
    {"id": "i_util", "for": ["Initiator"], "q": "Initiator utility for you means…",
     "a": [("lineups that land from far", {"lineups": 3, "postplant": 1}), ("buttons that just work", {"simple": 3}),
           ("missiles and mortars on their positions", {"deny": 2, "postplant": 2}), ("things that go through walls", {"deny": 2, "flash": 1})]},
    # ---- controllers
    {"id": "c_smoke", "for": ["Controller"], "q": "Smoking for an execute, you'd rather…",
     "a": [("place them from a map view, anywhere", {"smokes_far": 3}), ("throw one long wall across the site", {"walls": 3}),
           ("still smoke after I died", {"aggro": 2, "smokes_far": 1, "sustain": 1}), ("fewer smokes, but stuns and slows too", {"deny": 2, "team_util": 1})]},
    {"id": "c_then", "for": ["Controller"], "q": "Your smokes are down and the hit starts. You…",
     "a": [("go in with them, I fight too", {"aggro": 2}), ("stay back and smoke again later", {"postplant": 2, "hold": 1}),
           ("teleport around to catch a rotator", {"lurk": 3, "move": 1}), ("heal or buff the ones going in", {"team_util": 2, "sustain": 2})]},
    {"id": "c_def", "for": ["Controller"], "q": "On defense your smokes are for…",
     "a": [("slowing their push with a molly or poison", {"deny": 3}), ("one-way smokes and picks", {"aim": 1, "hold": 2}),
           ("helping the other site from far away", {"smokes_far": 3}), ("retakes, saved up", {"team_util": 2, "walls": 1})]},
    # ---- sentinels
    {"id": "s_setup", "for": ["Sentinel"], "q": "Your setup on a quiet site…",
     "a": [("traps everywhere, I hear everything", {"hold": 3, "info": 2}), ("a camera that watches for the team", {"info": 3, "lurk": 1}),
           ("a wall or slow to stop a rush", {"deny": 3, "hold": 1}), ("an Operator, and a way out", {"op": 3, "move": 1})]},
    {"id": "s_rush", "for": ["Sentinel"], "q": "Five rush your site. Your agent…",
     "a": [("buys time with a wall or slow", {"deny": 3}), ("lets the traps take one and tell the team", {"hold": 2, "info": 2}),
           ("heals and revives after", {"sustain": 3}), ("takes the first shot and teleports out", {"op": 2, "aim": 2, "move": 1})]},
    {"id": "s_attack", "for": ["Sentinel"], "q": "On attack a sentinel should…",
     "a": [("watch the flank with a trap", {"hold": 2, "lurk": 1}), ("clear corners with gadgets", {"info": 2, "team_util": 1}),
           ("lurk and catch rotations", {"lurk": 3}), ("hold a long angle with a big gun", {"op": 3})]},
]
BY_ID = {q["id"]: q for q in QUESTIONS}
CORE = ["first", "team", "duel", "complex"]
TOTAL = 16                                   # about 4 minutes


def new_seed() -> str:
    return secrets.token_hex(6)


def eligible(classes: list[str] | None) -> list[dict]:
    """The questions for these agent roles: everyone's, plus the ones of the roles he plays."""
    cs = set(classes or agent_roles.ROLES)
    return [q for q in QUESTIONS if q["for"] is None or cs & set(q["for"])]


def candidates(classes: list[str] | None) -> list[str]:
    cs = set(classes or agent_roles.ROLES)
    return [a for a in TRAITS if agent_roles.role_of(a) in cs]


def _match(traits: dict, agent: str) -> float:
    tr = TRAITS[agent]
    size = sum(v * v for v in tr.values()) ** 0.5 or 1.0
    return sum(traits.get(t, 0) * v for t, v in tr.items()) / size


def next_question(answers: dict, seed: str, classes: list[str] | None = None) -> dict | None:
    """5.3.2: the broad ones first, then the question whose answers best tell apart the agents leading so far
    (among the agent roles he plays), with a little randomness. None when the run is done."""
    pool = [q for q in eligible(classes) if q["id"] not in answers]
    if len(answers) >= min(TOTAL, len(eligible(classes))) or not pool:
        return None
    rng = random.Random(f"{seed}:{len(answers)}:{','.join(answers)}")
    core = [q for q in pool if q["id"] in CORE]
    if core:
        return rng.choice(core)
    sc = scores(answers)
    lead = sorted(candidates(classes), key=lambda a: -sc.get(a, 0))[:4]

    def split(q):
        best = set()
        for _t, w in q["a"]:
            if lead:
                best.add(max(lead, key=lambda a: _match(w, a)))
        own = 1.5 if q["for"] else 0.0                       # role questions say more than general ones
        return len(best) + own + rng.random()
    return max(pool, key=split)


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
         "op": "good with the Operator", "lurk": "lurks and flanks", "postplant": "strong after the plant", "flash": "flashes",
         "deny": "slows, stalls and stuns"}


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
            "classes": shown, "answered": len(answers), "of": TOTAL}


def coach_question(res: dict, role: str | None) -> str:
    who = f" as {role}" if role else ""
    return (f"I did the agent quiz{who}. It suggests {', '.join(res['top3'])}. Which one should I learn first, "
            "what are its key abilities to practise, and how do I start on it?")[:600]
