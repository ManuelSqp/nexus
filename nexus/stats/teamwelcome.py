"""5.68: Welcome to the team (Team › Welcome): a path for a new player. First a tour of where everything is in Nexus
(each stop says what the page is for and opens it); once the tour is done, what to learn: the callouts of each map in
the pool, the team's strats (with the strat quiz at the end). Each one ticks his own steps; the owner sees how far
everyone is."""
from __future__ import annotations

TOUR = [
    # id, endpoint, title, what it's for
    ("tour-home", "team_premier", "This week", "the team's start page: the next match, the week's map and what's due"),
    ("tour-avail", "team_availability", "Availability", "say when you can play; the bot asks in Discord too"),
    ("tour-strats", "team_strats", "Strat book", "every strat with your job in it, by map and side"),
    ("tour-practice", "team_practice", "Practice plan", "the week's practice, drill playlists and everyone's streak"),
    ("tour-match", "team_match", "Match screen", "on match day: the plan per round, on your phone"),
    ("tour-roles", "team_roles_page", "Roles", "who plays which role and agent, and how well it fits"),
    ("tour-comms", "team_comms", "Comms review", "voice chat reviewed by round, and the comms drill"),
    ("tour-goals", "team_goals", "Goals", "write your goals into the pool, privately"),
]
MAX_STRATS = 12


def steps(maps: list[str], strats: list[dict]) -> list[dict]:
    """[{id, part: tour|learn, title, what, endpoint, args}]"""
    out = [{"id": i, "part": "tour", "title": title, "what": what, "endpoint": ep, "args": {}} for i, ep, title, what in TOUR]
    for m in maps:
        out.append({"id": f"callouts-{m}", "part": "learn", "title": f"Callouts: {m}", "what": "every spot's name, until the quiz is easy",
                    "endpoint": "callouts", "args": {"map": m}})
    for s in strats:
        out.append({"id": f"strat-{s['id']}", "part": "learn", "title": f"Strat: {s['name']}",
                    "what": f"{s.get('map', '')} {s.get('side', '')}: know your job and the calls".strip(),
                    "endpoint": "strat_edit", "args": {"sid": s["id"]}})
    if strats:
        out.append({"id": "strat-quiz", "part": "learn", "title": "Strat quiz", "what": "the team's strats, asked back",
                    "endpoint": "strat_quiz", "args": {}})
    return out


def tour_done(ss: list[dict], done: set[str]) -> bool:
    return all(s["id"] in done for s in ss if s["part"] == "tour")


def open_step(ss: list[dict], done: set[str], sid: str) -> bool:
    """Learning steps open once the tour is done (the tour guide comes first)."""
    s = next((x for x in ss if x["id"] == sid), None)
    return s is not None and (s["part"] == "tour" or tour_done(ss, done))


def progress(ss: list[dict], done: set[str]) -> dict:
    n = sum(1 for s in ss if s["id"] in done)
    return {"done": n, "total": len(ss), "pct": round(100 * n / len(ss)) if ss else 0}
