"""4.98: Nexus as a Discord app (a bot), for what a webhook can't do: buttons people press and slash commands.

A webhook can only post. Buttons and commands need a Discord application: Discord sends every press and command to
Nexus (the "interactions endpoint", /api/discord/interactions), signed with the application's public key; Nexus
checks the signature (Ed25519), answers, and posts its own messages with the bot's token. Set up once per Nexus
(Settings › Discord app: application ID, public key, bot token); each team then names its Discord server and the
channel for the bot (team ⚙ Settings › Discord).

Commands (registered per server, so they show at once):
  /next                 the next match or event of the team, who's in, the buttons to answer
  /availability         the next days with Yes / Maybe / No buttons for each
  /strat <name>         a strat's calls and jobs, with the link
  /prep <opponent>      the boards prepared against a team, with the links
  /me                   5.7: link your Discord account to your player (or see who you're linked to)
Buttons: av:<team>:<day key>:<yes|maybe|no> on the availability messages; pressing one saves it for whoever pressed
(by the Discord ID on the team page) and the message updates with the new count. 5.7: someone Nexus doesn't know yet
gets a private "Which player are you?" menu (who:<team>:<answer>) of the players nobody has linked; picking himself
links him and saves the answer he pressed. me:<team>:unlink undoes a wrong link."""
from __future__ import annotations

import hashlib
import json
import re

API = "https://discord.com/api/v10"
PING, COMMAND, COMPONENT, AUTOCOMPLETE = 1, 2, 3, 4
PONG, MESSAGE, UPDATE = 1, 4, 7
EPHEMERAL = 64
STATES = (("yes", "Yes", 3), ("maybe", "Maybe", 2), ("no", "No", 4))       # (state, label, button style)
SNOWFLAKE = re.compile(r"^\d{15,22}$")
DAY_KEY = re.compile(r"^\d{4}-\d{2}-\d{2}(#p|#t|#e[0-9a-f]{8})?$")

COMMANDS = [
    {"name": "next", "description": "The team's next match or event: who's in, and answer", "type": 1},
    {"name": "availability", "description": "The next days: who can play, with buttons to answer", "type": 1},
    {"name": "strat", "description": "A strat's calls and jobs", "type": 1,
     "options": [{"type": 3, "name": "name", "description": "Part of the strat's name", "required": True}]},
    {"name": "prep", "description": "The boards prepared against a team", "type": 1,
     "options": [{"type": 3, "name": "opponent", "description": "Part of their name or tag", "required": True}]},
    {"name": "me", "description": "Link your Discord account to your player in Nexus", "type": 1},
    {"name": "vote", "description": "Vote on the map bans against an opponent, with buttons", "type": 1,
     "options": [{"type": 3, "name": "opponent", "description": "Part of their name or tag", "required": True}]},
    {"name": "stats", "description": "Your last 10 games in one message (link yourself with /me first)", "type": 1},
    {"name": "lineup", "description": "Find one of the team's lineups", "type": 1,
     "options": [{"type": 3, "name": "map", "description": "The map", "required": True},
                 {"type": 3, "name": "agent", "description": "The agent (optional)", "required": False}]},
    {"name": "today", "description": "The team's 10 minutes for today: warm-up, the week's map, the strat of the week", "type": 1},
]
SELECT = 3                                                    # a string select menu (component type)
WHO = re.compile(r"^who:(\d{1,9}):([0-9a-f]{8}|-)$")
MENU_MAX = 25                                                 # Discord's limit of options in a menu


def verify(public_key_hex: str, signature_hex: str, timestamp: str, body: bytes) -> bool:
    """Discord's signature on an interaction: Ed25519 over timestamp + raw body."""
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key_hex))
        key.verify(bytes.fromhex(signature_hex), timestamp.encode() + body)
        return True
    except Exception:
        return False


def snowflake(v) -> str:
    v = str(v or "").strip()
    return v if SNOWFLAKE.match(v) else ""


def buttons(tid: int, day: str, label: str = "", link: str = "") -> dict:
    """One row: (the day, greyed) Yes / Maybe / No (and a link)."""
    row = []
    if label:
        row.append({"type": 2, "style": 2, "label": label[:80], "custom_id": f"lbl:{tid}:{day}", "disabled": True})
    for st, lab, style in STATES:
        row.append({"type": 2, "style": style, "label": lab, "custom_id": f"av:{tid}:{day}:{st}"})
    if link and len(row) < 5:
        row.append({"type": 2, "style": 5, "label": "Nexus", "url": link[:512]})
    return {"type": 1, "components": row}


def parse_button(custom_id: str) -> tuple[int, str, str] | None:
    """av:<tid>:<day>:<state> -> (tid, day, state)"""
    p = str(custom_id or "").split(":")
    if len(p) != 4 or p[0] != "av" or p[3] not in ("yes", "maybe", "no") or not DAY_KEY.match(p[2]):
        return None
    try:
        return int(p[1]), p[2], p[3]
    except ValueError:
        return None


CHECKIN = re.compile(r"^ci:(\d{1,9}):(\d{4}-\d{2}-\d{2}):(comms|mood):([1-5])$")


def checkin_message(team: str, tid: int, day: str, label: str) -> dict:
    """5.13: after a match: comms and mood, 1 to 5, a button each (every player answers for himself)."""
    rows = []
    for field, title in (("comms", "Comms"), ("mood", "Mood")):
        rows.append({"type": 1, "components": [{"type": 2, "style": 2, "label": f"{title} {n}",
                                                "custom_id": f"ci:{tid}:{day}:{field}:{n}"} for n in range(1, 6)]})
    return {"content": f"🎮 **{team}: how did it go?** ({label})\nComms and mood, 1 (bad) to 5 (great). "
                       "Only you see your answer; the team page shows the average.",
            "components": rows, "allowed_mentions": {"parse": []}}


def parse_checkin(custom_id: str) -> tuple[int, str, str, int] | None:
    m = CHECKIN.match(str(custom_id or ""))
    return (int(m.group(1)), m.group(2), m.group(3), int(m.group(4))) if m else None


def localize(data: dict, tr) -> dict:
    """5.13: a message for a team that wants the bot in German: every line and button label through `tr`.
    Bold parts (**…**) are translated piece by piece, so the formatting stays."""
    def line(s: str) -> str:
        parts = s.split("**")
        return "**".join(tr(p) if p.strip() else p for p in parts)
    out = dict(data)
    if isinstance(out.get("content"), str):
        out["content"] = "\n".join(line(x) for x in out["content"].split("\n"))
    comps = []
    for row in out.get("components") or []:
        r = dict(row)
        r["components"] = []
        for c in row.get("components") or []:
            c = dict(c)
            for k in ("label", "placeholder"):
                if isinstance(c.get(k), str):
                    c[k] = tr(c[k])
            if c.get("options"):
                c["options"] = [dict(o, label=o["label"]) for o in c["options"]]      # names stay names
            r["components"].append(c)
        comps.append(r)
    if "components" in out:
        out["components"] = comps
    return out


def commands_hash() -> str:
    """Changes when the commands change: Nexus registers them again on its own (5.7)."""
    return hashlib.sha256(json.dumps(COMMANDS, sort_keys=True).encode()).hexdigest()[:16]


def who_menu(tid: int, answer: str, members: list[dict]) -> list[dict]:
    """5.7: "Which player are you?": the players nobody has linked yet (answer: the pending answer's key or '-')."""
    opts = [{"label": m["name"][:100], "value": str(m["pid"]),
             **({"description": m["riot_id"][:100]} if m.get("riot_id") else {})} for m in members][:MENU_MAX]
    return [{"type": 1, "components": [{"type": SELECT, "custom_id": f"who:{tid}:{answer}",
                                        "placeholder": "Which player are you?", "options": opts}]}]


def parse_who(custom_id: str) -> tuple[int, str] | None:
    m = WHO.match(str(custom_id or ""))
    return (int(m.group(1)), m.group(2)) if m else None


def unlink_button(tid: int) -> list[dict]:
    return [{"type": 1, "components": [{"type": 2, "style": 2, "label": "That's not me", "custom_id": f"me:{tid}:unlink"}]}]


def option(data: dict, name: str) -> str:
    for o in (data or {}).get("options") or []:
        if o.get("name") == name:
            return str(o.get("value") or "")
    return ""


def user_of(inter: dict) -> str:
    u = (inter.get("member") or {}).get("user") or inter.get("user") or {}
    return str(u.get("id") or "")


def day_line(s: dict) -> str:
    """'**Match Sat 05.12. 20:00** on Lotus · 4/5 · ✓ Ka, Obi · ? Rico · – Mist'"""
    head = f"**{s.get('what') or 'Match'} {s.get('label') or s.get('date')}{(' ' + s['time']) if s.get('time') else ''}**"
    if s.get("map"):
        head += f" on {s['map']}"
    if s.get("title"):
        head += f" ({s['title']})"
    yes, maybe, unknown, no = (s.get(k) or [] for k in ("yes", "maybe", "unknown", "no"))
    parts = [head, f"{len(yes)}/5"]
    if yes:
        parts.append("✓ " + ", ".join(m["name"] for m in yes))
    if maybe:
        parts.append("? " + ", ".join(m["name"] for m in maybe))
    if no:
        parts.append("✗ " + ", ".join(m["name"] for m in no))
    if unknown:
        parts.append("– " + ", ".join(m["name"] for m in unknown))
    return " · ".join(parts)


def days_message(team: str, sums: list[dict], tid: int, link: str = "", head: str = "") -> dict:
    """The availability message: a line per day and a row of buttons per day (5 days at most)."""
    sums = sums[:5]
    lines = [head or f"📅 **{team}: who can play?**"] + [day_line(s) for s in sums]
    if link:
        lines.append(f"All days: {link}")
    rows = [buttons(tid, s["day"], f"{s.get('what') or ''} {s.get('label') or ''}".strip()) for s in sums]
    return {"content": "\n".join(lines)[:1900], "components": rows, "allowed_mentions": {"parse": []}}


def strat_text(s: dict, card: dict, link: str = "") -> str:
    out = [f"**{s['name']}** · {s['map']} {s['side']} · {card.get('kind', '')}".rstrip(" ·")]
    for c in card.get("calls") or []:
        out.append(f"**{c['step']}:** {c['call']}")
    for a, j in (card.get("jobs") or {}).items():
        out.append(f"- {a}: {j}")
    if not card.get("calls") and not card.get("jobs") and card.get("notes"):
        out.append(card["notes"][:600])
    if link:
        out.append(link)
    return "\n".join(out)[:1900]


VOTE = re.compile(r"^vb:(\d+):([A-Za-z0-9-]{1,64}):([A-Za-z' ]{2,24})$")
MAX_BANS = 2


def vote_message(tid: int, team_id: str, opponent: str, pool: list[str], bans: dict[str, int], voters: int, link: str = "") -> dict:
    """5.69: /vote: a button per map of the pool; each press bans or un-bans it for whoever pressed (2 at most)."""
    lines = [f"🗳 **Map bans against {opponent}**: press up to {MAX_BANS} maps to ban ({voters} voted)"]
    for m, n in sorted(bans.items(), key=lambda kv: -kv[1]):
        if n:
            lines.append(f"{m}: {'█' * n} {n}")
    if link:
        lines.append(f"<{link}>")
    rows, row = [], []
    for m in pool[:25]:
        row.append({"type": 2, "style": 4 if bans.get(m) else 2, "label": f"{m} ({bans.get(m, 0)})"[:80],
                    "custom_id": f"vb:{tid}:{team_id}:{m}"[:100]})
        if len(row) == 5:
            rows.append({"type": 1, "components": row})
            row = []
    if row:
        rows.append({"type": 1, "components": row})
    return {"content": "\n".join(lines)[:2000], "components": rows, "allowed_mentions": {"parse": []}}


def parse_vote(custom_id: str) -> tuple[int, str, str] | None:
    m = VOTE.match(str(custom_id or ""))
    return (int(m.group(1)), m.group(2), m.group(3)) if m else None


def toggle_ban(bans: list[str], m: str) -> list[str]:
    """Press a map: ban it (the oldest of two goes) or take it back."""
    if m in bans:
        return [x for x in bans if x != m]
    return (bans + [m])[-MAX_BANS:]


def stats_text(name: str, rows: list[dict], link: str = "") -> str:
    """5.83: /stats: the last 10 games (newest first in the line of results)."""
    rs = sorted([r for r in rows if r.get("won") is not None], key=lambda r: str(r.get("started_at") or ""))[-10:]
    if not rs:
        return f"No games for **{name}** yet."
    w = sum(1 for r in rs if r["won"])
    acs = round(sum(r.get("acs") or 0 for r in rs) / len(rs))
    k, d = sum(r.get("kills") or 0 for r in rs), sum(r.get("deaths") or 0 for r in rs)
    from collections import Counter
    ag = ", ".join(a for a, _ in Counter(r.get("agent") for r in rs if r.get("agent")).most_common(3))
    line = " ".join("🟩" if r["won"] else "🟥" for r in reversed(rs))
    out = [f"📊 **{name}**: last {len(rs)} games", line, f"{w}–{len(rs) - w} · ACS {acs} · K/D {k / max(1, d):.2f} · {ag}"]
    if link:
        out.append(f"<{link}>")
    return "\n".join(out)


def lineup_text(rows: list[dict], map_name: str, agent: str, link_of) -> str:
    """5.83: /lineup."""
    if not rows:
        return f"No lineups on {map_name}" + (f" for {agent}" if agent else "") + " yet."
    out = [f"🎯 **Lineups: {map_name}" + (f", {agent}" if agent else "") + "**"]
    for r in rows[:6]:
        out.append(f"• **{r['title']}** ({r['agent']}{', ' + r['site'] if r.get('site') else ''}){': <' + r['url'] + '>' if r.get('url') else ''}")
    out.append(f"<{link_of(map_name)}>")
    return "\n".join(out)[:1900]


def today_text(team: str, steps: list[dict], link: str = "") -> str:
    """5.67: /today."""
    out = [f"📅 **{team}: today's 10 minutes**"]
    for i, s in enumerate(steps, 1):
        out.append(f"**{i}. {s['title']}** ({s['mins']} min): {s['detail']}")
    if link:
        out.append(f"<{link}>")
    return "\n".join(out)


def prep_text(opponent: str, boards: list[dict], base: str = "") -> str:
    """The boards against one team, by map."""
    if not boards:
        return f"No boards prepared against {opponent} yet."
    out = [f"🗂️ **Prepared against {opponent}** ({len(boards)} boards)"]
    by: dict[str, list] = {}
    for b in boards:
        by.setdefault(b["map"], []).append(b)
    for m in sorted(by):
        out.append(f"**{m}**")
        for b in by[m]:
            out.append(f"- {b['name']} ({b['side']})" + (f": {base}/teams/{b['tid']}/strats/{b['id']}" if base and b.get("tid") else ""))
    return "\n".join(out)[:1900]


def role_ping(role_id: str) -> str:
    return f"<@&{role_id}>" if snowflake(role_id) else ""
