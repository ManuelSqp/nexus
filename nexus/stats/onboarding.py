"""5.1: the "Getting started" list on the home page: what a new player sets up once, ticked by what Nexus sees
(nothing to tick by hand). It goes away when everything is done, or when it's hidden."""
from __future__ import annotations

STEPS = [
    # id, title, why
    ("player", "Add your player", "Your Riot ID, so Nexus can load your matches."),
    ("key", "Add the HenrikDev API key", "Without it no matches can be loaded (Settings, admins only)."),
    ("backup", "Switch on nightly backups", "Settings › Backups: point them at your NAS so a dead disk can't take everything (admins only)."),
    ("discord", "Connect Discord", "Settings › Discord: the bot for /stats, /lineup and match day posts (admins only)."),
    ("google", "Connect Google Calendar", "Settings › Google: matches and events in everyone's calendar (admins only, optional)."),
    ("team", "Create or join your team", "Premier, availability, strats and the review evening are per team."),
    ("app", "Install the Nexus app on your PC", "It uploads your matches out of Medal, your replay files and your game settings."),
    ("notify", "Turn on notifications", "Match day, reminders and reports, on your phone or as Windows notifications."),
    ("report", "Get your first coaching report", "Open a match and let the coach go through it round by round."),
    ("practice", "Do a first practice session", "The aim trainer, a drill on the map or the callout quiz: it starts your streak."),
]


def steps(facts: dict, urls: dict) -> list[dict]:
    """[{id, title, why, url, done}]. facts: id -> bool (None = doesn't apply to this user, e.g. the API key for a
    player who isn't an admin)."""
    out = []
    for sid, title, why in STEPS:
        done = facts.get(sid)
        if done is None:
            continue
        out.append({"id": sid, "title": title, "why": why, "url": urls.get(sid, ""), "done": bool(done)})
    return out


def card(facts: dict, urls: dict, hidden: bool) -> dict | None:
    """What the home page shows: None when hidden or when everything is done."""
    if hidden:
        return None
    ss = steps(facts, urls)
    done = sum(1 for s in ss if s["done"])
    if not ss or done == len(ss):
        return None
    nxt = next(s for s in ss if not s["done"])
    return {"steps": ss, "done": done, "total": len(ss), "next": nxt["id"], "pct": round(100 * done / len(ss))}
