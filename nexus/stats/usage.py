"""5.77: which parts of Nexus get used (Settings › Usage, admins). Per day and page kind: visits and how many
different accounts. Only counts, never which account or what was on the page. Kept for USAGE_DAYS days."""
from __future__ import annotations

USAGE_DAYS = 60

# endpoint -> a feature name people know (the rest show as their endpoint)
FEATURES = {
    "team_match": "Match screen", "team_premier": "This week", "team_availability": "Availability", "team_strats": "Strat book",
    "strat_edit": "Strat editor", "strat_3d": "Strat in 3D", "strat_rehearse": "Strat rehearsal", "strat_quiz": "Strat quiz",
    "team_lineups": "Lineups", "team_lineup_quiz": "Lineup quiz", "team_practice": "Practice plan", "team_evening": "Review evening",
    "team_checkin": "Check-in", "team_scrims": "Scrims", "scrim_board": "Find a scrim", "sub_pool": "Find a sub",
    "team_rounds": "Team rounds", "team_roles_page": "Roles", "team_comms": "Comms review", "team_comms_drill": "Comms drill",
    "team_goals": "Goal pool", "team_welcome": "Welcome tour", "team_clips": "Clip of the week", "team_month": "Month",
    "team_scouted": "Opponent page", "team_division": "Opponents", "team_records": "Records", "team_overview": "Player overview",
    "stats": "Stats", "progress": "Progress", "habits": "Habits", "today": "Today", "trainer": "Aim trainer",
    "aim_insights": "Aim insights", "strafe_drill": "Counter-strafe", "callouts": "Callouts quiz", "maps3d": "3D maps",
    "replay_view": "3D replay", "ask_coach": "Ask the coach", "job": "Reports", "index": "Home",
}


def add(data: dict, day: str, endpoint: str, uid: int) -> dict:
    """data: {day: {endpoint: [visits, [uids]]}} (the uid list only to count accounts; it's dropped after the day)."""
    d = data.setdefault(day, {})
    e = d.setdefault(endpoint, [0, []])
    e[0] += 1
    if uid not in e[1]:
        e[1].append(uid)
    return data


def compact(data: dict, today: str) -> dict:
    """Old days keep only the number of accounts, not who; days beyond USAGE_DAYS go."""
    out = {}
    for day in sorted(data)[-USAGE_DAYS:]:
        out[day] = {ep: [v[0], v[1] if day == today else (len(v[1]) if isinstance(v[1], list) else int(v[1]))]
                    for ep, v in data[day].items()}
    return out


def table(data: dict, days: list[str]) -> list[dict]:
    """[{feature, endpoint, visits, accounts (most on one day), days (days used)}] most used first."""
    agg: dict[str, dict] = {}
    for day in days:
        for ep, (n, who) in (data.get(day) or {}).items():
            a = agg.setdefault(ep, {"endpoint": ep, "feature": FEATURES.get(ep, ep.replace("_", " ")), "visits": 0, "accounts": 0, "days": 0})
            a["visits"] += n
            a["days"] += 1
            a["accounts"] = max(a["accounts"], len(who) if isinstance(who, list) else int(who))
    return sorted(agg.values(), key=lambda a: -a["visits"])


def unused(data: dict, days: list[str]) -> list[str]:
    seen = {ep for d in days for ep in (data.get(d) or {})}
    return sorted(name for ep, name in FEATURES.items() if ep not in seen)
