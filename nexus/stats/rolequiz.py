"""4.99: which role suits you: a short quiz about how you like to play, put together with what your games show
(stats/teamroles.py scores) and what your team is missing.

Each answer leans towards some team roles (Entry, Second entry, Lurker, Anchor, Support, IGL, Operator). The result:
the quiz's lean (0-100 per role), the games' scores when there are enough games with round data, and the team's open
roles; together they rank the roles, with the agents that fit the top one and the numbers to watch in it. "Ask the
coach about it" sends it all to the coach as a question.

4.99.1: about 5 minutes. A bank of questions (BANK); each run asks TOTAL of them, one at a time. It starts with
CORE_N broad ones picked at random, then each next question is the one that best tells apart the roles leading so
far (and roles that haven't been asked about enough), with a little randomness. So two players who answer
differently get different follow-ups, and the same player gets a different set when he takes it again. Answers
are shown in a shuffled order. The lean is measured against what the asked questions could give each role, so a
role isn't ahead just because it was asked about more often."""
from __future__ import annotations

import random
import secrets

ROLES = ["Entry", "Second entry", "Lurker", "Anchor", "Support", "IGL", "Operator"]

QUESTIONS = [
    {"id": "start", "q": "The round starts on attack. Where do you want to be?",
     "a": [("First through the door when we hit", {"Entry": 3}), ("Right behind the first one, ready to trade", {"Second entry": 3}),
           ("Somewhere else on the map, alone, waiting for the timing", {"Lurker": 3}),
           ("Behind the team, throwing utility for them", {"Support": 3})]},
    {"id": "clutch", "q": "You're last alive, 1v2. What's going on in your head?",
     "a": [("Find an isolated fight and take it fast", {"Entry": 1, "Lurker": 1}), ("Play time, sound and the spike", {"Anchor": 2, "Lurker": 1}),
           ("I'd rather not be the last one alive", {"Support": 1, "Second entry": 1}), ("Where they are and what they'll do next", {"IGL": 2})]},
    {"id": "calls", "q": "In comms you…",
     "a": [("call what we do next, also mid-round", {"IGL": 3}), ("give the info: where, how many, what utility", {"Support": 2, "Anchor": 1}),
           ("say little and play", {"Entry": 1, "Lurker": 1, "Operator": 1}), ("ask for the call and follow it", {"Second entry": 2})]},
    {"id": "defense", "q": "On defense you like most…",
     "a": [("holding a site alone and making it hard", {"Anchor": 3}), ("pushing for early info or a pick", {"Entry": 1, "Lurker": 1}),
           ("a long angle with a big gun", {"Operator": 3}), ("rotating to help where it's needed", {"Support": 2, "IGL": 1})]},
    {"id": "aim", "q": "Your aim is…",
     "a": [("my strength: I win most duels", {"Entry": 2, "Operator": 1}), ("solid, I win the ones I take", {"Second entry": 1, "Anchor": 1}),
           ("okay: I win rounds with utility and position", {"Support": 2, "IGL": 1}), ("best when I see them first", {"Lurker": 2, "Operator": 1})]},
    {"id": "util", "q": "Utility for you is…",
     "a": [("my own entry: flash and go", {"Entry": 2}), ("for the others: smokes, flashes, recon for them", {"Support": 3}),
           ("traps and holding ground", {"Anchor": 2}), ("a tool to make the call work", {"IGL": 2})]},
    {"id": "round", "q": "What you remember after a good game…",
     "a": [("the opening kills", {"Entry": 2}), ("the flank that broke their rotation", {"Lurker": 3}),
           ("the round we won because the call was right", {"IGL": 3}), ("the retake I held alone until help came", {"Anchor": 2}),
           ("the Operator picks", {"Operator": 3})]},
    {"id": "pressure", "q": "When the team is losing…",
     "a": [("I take the fights nobody wants", {"Entry": 2}), ("I change the plan and say it", {"IGL": 3}),
           ("I play safer so we don't throw rounds", {"Anchor": 1, "Support": 1}), ("I look for something they don't expect", {"Lurker": 2})]},
]

E, S, L, A, P, I, O = "Entry", "Second entry", "Lurker", "Anchor", "Support", "IGL", "Operator"
MORE = [
    {"id": "peek", "q": "Someone has to peek a contested angle to start the hit. You…",
     "a": [("go: that's my job", {E: 3}), ("want to be the one trading whoever peeks", {S: 3}),
           ("flash or recon it for the one who goes", {P: 3}), ("would rather already be somewhere else on the map", {L: 2})]},
    {"id": "trade", "q": "Your entry dies in the first second of the hit. What do you do?",
     "a": [("trade him right away, that's why I was there", {S: 3}), ("take the space he made and keep going", {E: 2, S: 1}),
           ("fall back and call a new plan", {I: 3}), ("hold my flank, it's not my fight", {L: 2, A: 1})]},
    {"id": "solo_site", "q": "You're alone on B and hear four coming. You…",
     "a": [("delay with utility and fall back for the retake", {A: 3}), ("take one aggressive duel, then fall back", {E: 1, A: 1}),
           ("call it fast and early and save myself", {P: 1, I: 2}), ("hold the long angle and take the first pick", {O: 3})]},
    {"id": "info", "q": "Early in a defense round, what helps the team most from you?",
     "a": [("an early pick or contact from pushing", {E: 2, L: 1}), ("recon or info utility on their default", {P: 3}),
           ("not dying and holding my site", {A: 3}), ("watching mid and telling them where to rotate", {I: 2, P: 1})]},
    {"id": "eco", "q": "We're on an eco round. You…",
     "a": [("stack up and rush with the team", {E: 1, S: 2}), ("play off an angle alone for a gun", {L: 3}),
           ("decide what the team buys and how we play it", {I: 3}), ("save utility and play for exit frags", {A: 1, P: 1})]},
    {"id": "op_round", "q": "The team has money for one Operator. Who gets it?",
     "a": [("me, I want it", {O: 3}), ("whoever holds the long angle, I'm fine either way", {A: 1, P: 1}),
           ("not me, I'd rather have a rifle and go in", {E: 2, S: 1}), ("I decide that based on the plan", {I: 2})]},
    {"id": "op_feel", "q": "Holding an angle with the Operator for a whole round feels…",
     "a": [("perfect, one shot one kill", {O: 3}), ("boring, I want to move", {E: 2, L: 1}),
           ("fine if it helps the call", {I: 1, P: 1}), ("okay, but I'd rather hold with utility", {A: 2})]},
    {"id": "late_round", "q": "Late in an attack round, 3v3, nobody has the spike planted. You want to…",
     "a": [("call the hit and where", {I: 3}), ("be the one who opens it", {E: 3}),
           ("already be behind them for the rotation", {L: 3}), ("throw what I have left for the team", {P: 2})]},
    {"id": "comms_mid", "q": "Mid-round your team is quiet. You…",
     "a": [("start calling what we do", {I: 3}), ("give what I see, short and clear", {P: 2, A: 1}),
           ("stay quiet and play my part", {L: 2, E: 1}), ("wait for someone to call it", {S: 2})]},
    {"id": "review", "q": "In the review after a lost round you're most interested in…",
     "a": [("why the call didn't work", {I: 3}), ("why the duel I took went wrong", {E: 2, O: 1}),
           ("where my utility should have gone", {P: 3}), ("why the site fell", {A: 3})]},
    {"id": "agent_pick", "q": "Agent select, everyone is waiting for you. You lock…",
     "a": [("a duelist", {E: 3, O: 1}), ("an initiator", {S: 1, P: 2}), ("a controller", {I: 2, P: 1}),
           ("a sentinel", {A: 3, L: 1})]},
    {"id": "fav_kill", "q": "The kill that feels best…",
     "a": [("the first kill of the round, going in", {E: 3}), ("the kill behind them they never saw", {L: 3}),
           ("the trade that saved my teammate", {S: 3}), ("the long Operator shot", {O: 3})]},
    {"id": "lose_duel", "q": "You lost three opening duels in a row. Next round you…",
     "a": [("take the fourth: someone has to", {E: 3}), ("let someone else go first and trade", {S: 2, P: 1}),
           ("change the plan so we don't need that duel", {I: 2}), ("play somewhere quieter", {L: 2, A: 1})]},
    {"id": "spike", "q": "Who should carry the spike, if it's up to you?",
     "a": [("me, I like deciding where it goes", {I: 2, L: 1}), ("the one behind the entry", {S: 2}),
           ("not me, I'm the first one in", {E: 2}), ("whoever plays safe and stays alive", {P: 1, A: 1})]},
    {"id": "retake", "q": "Retake time. Where do you want to be?",
     "a": [("first in, clearing close angles", {E: 2, S: 1}), ("with utility, clearing for the team", {P: 3}),
           ("coming from a different angle than the rest", {L: 2}), ("calling where and when we go", {I: 3})]},
    {"id": "post_plant", "q": "Spike is down. You…",
     "a": [("hold a cross angle and wait", {A: 2, O: 1}), ("play far away and hunt the defuser", {L: 3}),
           ("place utility to stop the defuse", {P: 3}), ("go for kills before they group up", {E: 2})]},
    {"id": "practice", "q": "Your favourite kind of practice…",
     "a": [("deathmatch and aim training", {E: 2, O: 1}), ("lineups and utility", {P: 3}),
           ("watching pro games and thinking about strats", {I: 3}), ("holding angles and crosshair placement", {A: 2, O: 1})]},
    {"id": "map_time", "q": "On a new map you first learn…",
     "a": [("the entry routes and common angles", {E: 2, S: 1}), ("the flank routes and timings", {L: 3}),
           ("the lineups", {P: 2, A: 1}), ("how the rotations work for the team", {I: 3})]},
    {"id": "teamwork", "q": "A good teammate is someone who…",
     "a": [("goes in first so others can play off him", {E: 2}), ("is right there to trade", {S: 3}),
           ("makes everyone else better with utility", {P: 3}), ("keeps calm and keeps everyone on the plan", {I: 3})]},
    {"id": "alone", "q": "Playing far from the team feels…",
     "a": [("great, that's where I make plays", {L: 3}), ("fine when I'm holding a site", {A: 2}),
           ("uncomfortable, I want a teammate close", {S: 2, P: 1}), ("okay with an Operator", {O: 2})]},
    {"id": "pressure_def", "q": "They hit your site with everything. Your instinct:",
     "a": [("hold with utility and stay alive", {A: 3}), ("swing and try to win it", {E: 2}),
           ("call the rotation right away", {I: 2, P: 1}), ("fall back and play the retake", {S: 1, P: 1})]},
    {"id": "strengths", "q": "Teammates would say your strength is…",
     "a": [("making space", {E: 3}), ("reading the game", {I: 2, L: 1}), ("utility", {P: 3}), ("holding", {A: 3})]},
    {"id": "risk", "q": "How much risk do you like?",
     "a": [("a lot: high risk, high impact", {E: 2, L: 1}), ("calculated: I take fights I can win", {S: 1, O: 1, A: 1}),
           ("little: alive and useful beats a risky kill", {P: 2, A: 1}), ("depends on the call", {I: 2})]},
    {"id": "timing", "q": "Timing for you means…",
     "a": [("hitting the second the utility lands", {E: 2, S: 1}), ("waiting for the rotation to go and then moving", {L: 3}),
           ("deciding when the team goes", {I: 3}), ("knowing when to fall back", {A: 2})]},
    {"id": "util_count", "q": "At round end, how much of your utility did you use?",
     "a": [("all of it, for my own fights", {E: 2}), ("all of it, mostly for others", {P: 3}),
           ("some, I keep traps for later", {A: 2, L: 1}), ("whatever the call needed", {I: 2})]},
    {"id": "first_death", "q": "You died first in the round. Usually because…",
     "a": [("I went in first: that's the job", {E: 3}), ("I pushed for info", {L: 1, P: 1}),
           ("they hit my site and I was alone", {A: 2}), ("I peeked the Operator angle", {O: 2})]},
    {"id": "voice", "q": "Your voice in comms is mostly…",
     "a": [("calls: go, wait, rotate", {I: 3}), ("info: two B, one main", {P: 2, A: 1}),
           ("short: 'going', 'one hit'", {E: 2, S: 1}), ("quiet, I listen", {L: 2, O: 1})]},
    {"id": "default", "q": "On an attack default you like to…",
     "a": [("take map control in the middle", {S: 1, I: 1, P: 1}), ("lurk the other side", {L: 3}),
           ("hold for a pick with the Operator", {O: 3}), ("wait with the team and go first when we hit", {E: 2})]},
    {"id": "rotate", "q": "Rotating between sites is…",
     "a": [("my thing: I go where it's needed", {P: 2, I: 1}), ("something I avoid: I hold my site", {A: 3}),
           ("something I call for others", {I: 3}), ("my chance to flank", {L: 2})]},
    {"id": "stats", "q": "Which number would you want to be best on the team?",
     "a": [("first kills", {E: 3}), ("assists", {P: 3}), ("KAST", {S: 2, I: 1}), ("clutches won", {A: 2, L: 1})]},
    {"id": "mistake", "q": "A teammate makes the same mistake again. You…",
     "a": [("say it calmly after the round and what to do instead", {I: 3}), ("play so it hurts less, say nothing", {P: 2, S: 1}),
           ("focus on my own game", {L: 2, E: 1}), ("bring it up in the review", {I: 1, A: 1})]},
]
BANK = QUESTIONS + MORE
BY_ID = {q["id"]: q for q in BANK}
CORE = [q["id"] for q in QUESTIONS]        # the first questions of a run come from these broad ones
CORE_N = 6
TOTAL = 20                                  # about 5 minutes (~15 s a question)

WATCH = {           # the numbers to watch in each role (games' metrics)
    "Entry": [("first_in_att", "in the first fight on attack", True), ("opening_att", "opening duels on attack", True)],
    "Second entry": [("trade_share", "of your kills are trades", True), ("opening_att", "opening duels on attack", True)],
    "Lurker": [("iso_att", "of your attack fights away from the team", True), ("iso_att_kills", "of your attack kills come from there", True)],
    "Anchor": [("def_site_focus", "of your defense fights on one site", True), ("def_survive", "alive at the end of defense rounds", True)],
    "Support": [("apr", "assists per round", True), ("trade_share", "of your kills are trades", True)],
    "IGL": [("survive", "alive at round end", True), ("kast", "KAST", True)],
    "Operator": [("op_share", "of rounds with the Operator", True)],
}


def clean_answers(form) -> dict:
    """The 4.99 form (all questions at once); kept for old saved answers and scripts."""
    out = {}
    for q in BANK:
        try:
            i = int(form.get(q["id"], ""))
        except (TypeError, ValueError):
            continue
        if 0 <= i < len(q["a"]):
            out[q["id"]] = i
    return out


def possible(answers: dict) -> dict[str, int]:
    """What the asked questions could give each role at most."""
    top = {r: 0 for r in ROLES}
    for qid in answers:
        q = BY_ID.get(qid)
        if q:
            for r in ROLES:
                top[r] += max(w.get(r, 0) for _a, w in q["a"])
    return top


def picks(v, n: int) -> list[int]:
    """5.1: an answer is one option (int, as saved before) or several (list); valid, unique, in order."""
    vals = v if isinstance(v, list) else [v]
    out = []
    for x in vals:
        if isinstance(x, int) and not isinstance(x, bool) and 0 <= x < n and x not in out:
            out.append(x)
    return out


def lean(answers: dict) -> dict[str, int]:
    """0-100 per role: points got / points the asked questions could give that role (4.99.1). 5.1: with several
    options picked, each gives its share (the average), so ticking more doesn't score more."""
    raw = {r: 0.0 for r in ROLES}
    for qid, v in answers.items():
        q = BY_ID.get(qid)
        ps = picks(v, len(q["a"])) if q else []
        for i in ps:
            for r, w in q["a"][i][1].items():
                raw[r] += w / len(ps)
    top = possible(answers)
    return {r: round(100 * raw[r] / top[r]) if top[r] else 0 for r in ROLES}


def _splits(q: dict, roles: list[str]) -> int:
    """How many of these roles lead to different answers of q (1 role per answer counted once)."""
    seen = set()
    for _a, w in q["a"]:
        best = max(w, key=w.get) if w else None
        if best in roles:
            seen.add(best)
    return len(seen)


def next_question(answers: dict, seed: str) -> dict | None:
    """The next question of a run, or None when it's done. Deterministic for (answers, seed)."""
    if len(answers) >= TOTAL:
        return None
    rng = random.Random(f"{seed}:{len(answers)}:{','.join(answers)}")
    left = [q for q in BANK if q["id"] not in answers]
    if not left:
        return None
    if len(answers) < CORE_N:
        core = [q for q in left if q["id"] in CORE]
        if core:
            return rng.choice(core)
    le, poss = lean(answers), possible(answers)
    lead = sorted(ROLES, key=lambda r: (-le[r], r))[:3]
    thin = [r for r in ROLES if poss[r] < 6]                 # roles the run hasn't asked about enough yet

    def score(q):
        return 2 * _splits(q, lead[:2]) + _splits(q, lead) + 1.5 * _splits(q, thin) + 2 * rng.random()
    return max(left, key=score)


def options(q: dict, seed: str) -> list[tuple[int, str]]:
    """The answers of q in this run's order: [(original index, text)]."""
    idx = list(range(len(q["a"])))
    random.Random(f"{seed}:{q['id']}").shuffle(idx)
    return [(i, q["a"][i][0]) for i in idx]


def new_seed() -> str:
    return secrets.token_hex(6)


def sureness(le: dict) -> str:
    """How clearly the answers point to one role: clear / close."""
    v = sorted(le.values(), reverse=True)
    return "clear" if len(v) > 1 and v[0] - v[1] >= 15 else "close"


def result(answers: dict, games: dict | None, team_open: list[str] | None = None, metrics: dict | None = None,
           agents_for=None) -> dict:
    """answers: question id -> option index. games: teamroles.scores() ({} with too few games). team_open: roles
    nobody in the team holds. -> {rows (ranked), top, quiz_only, watch, agents}"""
    q = lean(answers)
    g = {r: (games or {}).get(r, {}).get("score") for r in ROLES}
    have_games = any(v is not None for v in g.values())
    team_open = team_open or []
    rows = []
    for r in ROLES:
        score = q[r] if not have_games or g[r] is None else round(0.5 * q[r] + 0.5 * g[r])
        bonus = 8 if r in team_open else 0
        rows.append({"role": r, "quiz": q[r], "games": g[r], "open": r in team_open, "score": min(100, score + bonus),
                     "evidence": (games or {}).get(r, {}).get("evidence", [])})
    rows.sort(key=lambda x: -x["score"])
    top = rows[0]["role"]
    watch = []
    for k, label, _up in WATCH.get(top, []):
        v = (metrics or {}).get(k)
        if v is not None:
            watch.append({"label": label, "value": f"{v:.2f}" if k == "apr" else f"{v:.0%}"})
    return {"rows": rows, "top": top, "second": rows[1]["role"], "quiz_only": not have_games, "watch": watch,
            "agents": agents_for(top) if agents_for else [], "answered": len(answers), "of": TOTAL, "sure": sureness(q)}


def coach_question(res: dict) -> str:
    """What "Ask the coach about it" asks."""
    lines = [f"I did the role quiz. It says {res['top']}, then {res['second']}."]
    tops = ", ".join(f"{r['role']} {r['score']}" for r in res["rows"][:4])
    lines.append(f"Scores: {tops}.")
    if not res["quiz_only"]:
        lines.append("That's my answers and my games together.")
    if any(r["open"] for r in res["rows"][:3]):
        lines.append("My team has nobody in " + ", ".join(r["role"] for r in res["rows"] if r["open"]) + ".")
    lines.append("Which role should I play, which agents should I learn for it, and what should I practise first?")
    return " ".join(lines)[:600]
