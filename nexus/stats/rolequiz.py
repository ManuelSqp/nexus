"""4.99: which role suits you: a short quiz about how you like to play, put together with what your games show
(stats/teamroles.py scores) and what your team is missing.

Each answer leans towards some team roles (Entry, Second entry, Lurker, Anchor, Support, IGL, Operator). The result:
the quiz's lean (0-100 per role), the games' scores when there are enough games with round data, and the team's open
roles; together they rank the roles, with the agents that fit the top one and the numbers to watch in it. "Ask the
coach about it" sends it all to the coach as a question."""
from __future__ import annotations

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
    out = {}
    for q in QUESTIONS:
        try:
            i = int(form.get(q["id"], ""))
        except (TypeError, ValueError):
            continue
        if 0 <= i < len(q["a"]):
            out[q["id"]] = i
    return out


def lean(answers: dict) -> dict[str, int]:
    """0-100 per role from the quiz."""
    raw = {r: 0 for r in ROLES}
    top = {r: 0 for r in ROLES}
    for q in QUESTIONS:
        best = {r: max(w.get(r, 0) for _a, w in q["a"]) for r in ROLES}
        for r in ROLES:
            top[r] += best[r]
        i = answers.get(q["id"])
        if i is None:
            continue
        for r, w in q["a"][i][1].items():
            raw[r] += w
    return {r: round(100 * raw[r] / top[r]) if top[r] else 0 for r in ROLES}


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
            "agents": agents_for(top) if agents_for else [], "answered": len(answers), "of": len(QUESTIONS)}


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
