"""5.77: which parts of Nexus get used (Settings › Usage, admins). Per day and page kind: visits and how many
different accounts. Only counts, never which account or what was on the page. Kept for USAGE_DAYS days.

Besides website pages (keyed by endpoint), two more kinds of use are counted (freeze), so features used outside the
website don't look unused in the review:
- the Windows app: "app:<feature>" (APP), counted per Nexus account;
- the Discord bot: "discord:/<command>" for slash commands, "discord:btn:<kind>" for buttons, counted per Discord
  account (an account there is a Discord user, not a Nexus one)."""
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
    "team_scouted": "Opponent page", "team_division": "Opponents", "team_records": "Records", "team_overview": "Player overview", "team_mate": "Teammate page", "team_questions": "Open strat questions", "team_polls": "Polls", "team_rules": "Team rules",
    "stats": "Stats", "progress": "Progress", "habits": "Habits", "today": "Today", "trainer": "Aim trainer",
    "aim_insights": "Aim insights", "strafe_drill": "Counter-strafe", "callouts": "Callouts quiz", "maps3d": "3D maps",
    "replay_view": "3D replay", "ask_coach": "Ask the coach", "job": "Reports", "index": "Home",
}


# the Windows app's endpoints -> one feature each (its heartbeats together as "running"); login/logout aren't use
APP = {
    "companion_status": ("app:running", "App: running"), "companion_me": ("app:running", "App: running"),
    "companion_inbox": ("app:running", "App: running"), "api_companion_playing": ("app:running", "App: running"),
    "companion_upload_begin": ("app:recordings", "App: recording uploads"),
    "companion_replay": ("app:replays", "App: replay files"),
    "companion_clip": ("app:clips", "App: clips"),
    "companion_game_settings": ("app:settings", "App: game settings"),
    "companion_game_log": ("app:game_log", "App: game log"),
    "companion_kovaaks": ("app:kovaaks", "App: KovaaK's"), "companion_playlists": ("app:kovaaks", "App: KovaaK's"),
    "companion_matches": ("app:matches", "App: match list"),
}
APP_SKIP = {"companion_login", "companion_logout", "companion_upload_chunk", "companion_replays_check"}
APP_NAMES = {key: name for key, name in APP.values()}

# Discord button kinds (the custom_id's first part) -> what people know them as
DISCORD_BUTTONS = {"av": "availability", "lbl": "availability", "ci": "check-in", "vb": "votes", "who": "linking",
                   "me": "linking"}


def app_key(endpoint: str) -> str | None:
    """The usage key for a Windows app request, or None if it isn't counted."""
    if endpoint in APP_SKIP:
        return None
    return APP[endpoint][0] if endpoint in APP else "app:" + endpoint


def discord_key(interaction: dict) -> str | None:
    """The usage key for a Discord interaction: a slash command (type 2) or a button (type 3)."""
    data = interaction.get("data") or {}
    if interaction.get("type") == 2 and data.get("name"):
        return "discord:/" + str(data["name"])[:32]
    if interaction.get("type") == 3:
        kind = str(data.get("custom_id") or "").split(":", 1)[0]
        return "discord:btn:" + (DISCORD_BUTTONS.get(kind) or kind[:16] or "other")
    return None


def feature_name(key: str) -> str:
    if key in FEATURES:
        return FEATURES[key]
    if key in APP_NAMES:
        return APP_NAMES[key]
    if key.startswith("discord:/"):
        return "Discord " + key[len("discord:"):]
    if key.startswith("discord:btn:"):
        return "Discord buttons: " + key[len("discord:btn:"):]
    if key.startswith("app:"):
        return "App: " + key[4:].replace("_", " ")
    return key.replace("_", " ")


def add(data: dict, day: str, endpoint: str, uid: int | str) -> dict:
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
            a = agg.setdefault(ep, {"endpoint": ep, "feature": feature_name(ep), "visits": 0, "accounts": 0, "days": 0})
            a["visits"] += n
            a["days"] += 1
            a["accounts"] = max(a["accounts"], len(who) if isinstance(who, list) else int(who))
    return sorted(agg.values(), key=lambda a: -a["visits"])


def unused(data: dict, days: list[str], discord_commands: list[str] | None = None) -> list[str]:
    """Known features nobody used in `days`. discord_commands: the bot's slash commands, when a bot is set up."""
    seen = {ep for d in days for ep in (data.get(d) or {})}
    known = dict(FEATURES)
    known.update({"discord:/" + c: feature_name("discord:/" + c) for c in discord_commands or []})
    return sorted(name for ep, name in known.items() if ep not in seen)



# ---------------------------------------------------------------- the cut list: every page, not only the named ones
SKIP_PREFIXES = ("api_", "companion_", "static", "settings", "login", "logout", "signup", "passkey", "discord_login",
                 "reset", "invite", "two_factor", "sw", "manifest", "healthz", "status_page", "offline", "share_",
                 "shared_", "player_card", "account", "onboarding", "admin")


def pages(endpoints: list[str]) -> list[str]:
    """Every page people open on purpose: the app's GET endpoints minus API, the Windows app, files, sign-in and
    settings."""
    return sorted(e for e in set(endpoints) if not e.startswith(SKIP_PREFIXES) and "." not in e)


def cut_list(data: dict, days: list[str], endpoints: list[str]) -> list[str]:
    """The pages nobody opened in these days, by name: the candidates to remove (AGENTS.md, Limits)."""
    seen = {ep for d in days for ep in (data.get(d) or {})}
    return [feature_name(e) for e in pages(endpoints) if e not in seen]


def counting_since(data: dict) -> str:
    return min(data) if data else ""
