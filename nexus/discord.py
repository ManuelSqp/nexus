"""Discord webhooks: match prep (comps + game plans) and the weekly focus.

A webhook URL is all it needs (channel settings -> Integrations -> Webhooks -> New Webhook).
Posts never ping anyone (allowed_mentions is empty)."""
from __future__ import annotations

import re
import time

import requests

WEBHOOK_RE = re.compile(r"^https://(?:canary\.|ptb\.)?(?:discord|discordapp)\.com/api/webhooks/\d+/[\w-]+$")
RED, TEAL, AMBER = 0xFF4655, 0x2DD4BF, 0xF2B84B
MAX_EMBEDS = 10


class DiscordError(RuntimeError):
    pass


def valid_url(url: str) -> bool:
    return bool(WEBHOOK_RE.match((url or "").strip()))


def _cut(s: str, n: int) -> str:
    s = s or ""
    return s if len(s) <= n else s[: n - 1] + "…"


def _send(session, url: str, **kw):
    """The webhook URL is a password, and requests puts it in its error texts, which teammates can see."""
    try:
        return (session or requests).post(url, **kw)
    except requests.RequestException as e:
        raise DiscordError(f"Could not reach Discord ({e.__class__.__name__})") from None


# where each kind of post goes: its own channel if set, else #match-prep, else #weekly-focus
CHANNELS = {"prep": ("prep_url", "focus_url"), "focus": ("focus_url", "prep_url"),
            "review": ("review_url", "prep_url", "focus_url"), "clip": ("clips_url", "prep_url", "focus_url")}


def channel(info: dict | None, kind: str = "prep") -> str:
    info = info or {}
    return next((info[k] for k in CHANNELS.get(kind, CHANNELS["prep"]) if info.get(k)), "")


# webhook URL -> interface language of the team it belongs to (set by the web app; English when unknown)
LANG_OF = None


def _lang(url: str) -> str | None:
    try:
        return LANG_OF(url) if LANG_OF else None
    except Exception:
        return None


def _translate(lang: str | None, content: str, embeds: list[dict]) -> tuple[str, list[dict]]:
    if not lang or lang == "en":
        return content, embeds
    from .i18n import tr
    out = []
    for e in embeds:
        e = dict(e)
        for k in ("title", "description"):
            if e.get(k):
                e[k] = tr(e[k], lang)
        if e.get("fields"):
            e["fields"] = [dict(f, name=tr(f.get("name", ""), lang), value=tr(f.get("value", ""), lang)) for f in e["fields"]]
        if (e.get("footer") or {}).get("text"):
            e["footer"] = dict(e["footer"], text=tr(e["footer"]["text"], lang))
        out.append(e)
    return tr(content, lang), out


def post(url: str, content: str = "", embeds: list[dict] | None = None, session=None, mentions: list[str] | None = None,
         roles: list[str] | None = None) -> None:
    """mentions: Discord user IDs that may be pinged (<@id> in content); roles (4.98): role IDs (<@&id>); nobody
    else, no @everyone."""
    if not valid_url(url):
        raise DiscordError("That's not a Discord webhook URL")
    content, embeds = _translate(_lang(url), content, embeds or [])
    chunks = [embeds[i:i + MAX_EMBEDS] for i in range(0, len(embeds), MAX_EMBEDS)] or [[]]
    for i, chunk in enumerate(chunks):
        allowed = {"parse": [], "users": [m for m in (mentions or []) if str(m).isdigit()][:20]} if mentions else {"parse": []}
        if roles:
            allowed["roles"] = [r for r in roles if str(r).isdigit()][:20]
        body = {"username": "Nexus", "allowed_mentions": allowed, "embeds": chunk}
        if i == 0 and content:
            body["content"] = _cut(content, 1900)
        for attempt in range(3):
            r = _send(session, url, json=body, timeout=15)
            if r.status_code == 429 and attempt < 2:          # rate limited: wait as told
                try:
                    time.sleep(min(10.0, float(r.json().get("retry_after", 2))))
                except Exception:
                    time.sleep(2)
                continue
            if r.status_code >= 300:
                raise DiscordError(f"Discord answered {r.status_code}: {_cut(r.text, 200)}")
            break


def post_file(url: str, content: str, filename: str, data: bytes, session=None, content_type: str = "image/png") -> None:
    """One message with an attached file (e.g. a strat board as PNG, a clip as MP4)."""
    import json as _json
    if not valid_url(url):
        raise DiscordError("That's not a Discord webhook URL")
    content, _ = _translate(_lang(url), content, [])
    payload = {"username": "Nexus", "allowed_mentions": {"parse": []}, "content": _cut(content, 1900)}
    r = _send(session, url, data={"payload_json": _json.dumps(payload)},
              files={"files[0]": (filename, data, content_type)}, timeout=60)
    if r.status_code >= 300:
        raise DiscordError(f"Discord answered {r.status_code}: {_cut(r.text, 200)}")


def prep_embeds(team_name: str, maps: list[dict], plans: dict[str, dict]) -> list[dict]:
    """maps: [{"map", "comps": [comp, ...]}] (top comps); plans: map -> saved game plans."""
    out = []
    for m in maps:
        lines = []
        for i, c in enumerate(m["comps"][:3], 1):
            picks = " · ".join(f"**{p['agent']}** ({p['player']})" for p in c["picks"])
            lines.append(f"**{i}.** {picks}  `{c['pattern']}`")
        fields = []
        for p in (plans.get(m["map"]) or {}).get("plans", [])[:3]:
            steps = "\n".join(f"• **{s['player']}**: {s['what']}" for s in p.get("steps", []) if s.get("what"))
            extra = f"\n⏱ {p['timing']}" if p.get("timing") else ""
            if p.get("if_then"):
                extra += "\n↪ " + " / ".join(p["if_then"][:2])
            fields.append({"name": _cut(f"{'⚔' if p.get('side') == 'attack' else '🛡'} {p['title']}", 256),
                           "value": _cut(f"{p.get('idea', '')}\n{steps}{extra}", 1024)})
        opp = (plans.get(m["map"]) or {}).get("_opponent")      # 4.19: counter-plans from replay scouting
        out.append({"title": f"{m['map']}" + (f" · vs {opp}" if opp else ""), "color": RED, "description": _cut("\n".join(lines) or "No comp (not enough data).", 4000),
                    "fields": fields[:6], "footer": {"text": f"{team_name} · Nexus"}})
    return out


def focus_embeds(team_name: str, week: str, players: list[dict]) -> list[dict]:
    """players: [{"name", "roles", "focus": {...}}]"""
    out = []
    for p in players:
        f = p.get("focus") or {}
        if not f.get("focus"):
            continue
        n = f.get("number_to_watch") or {}
        body = f"{f.get('why', '')}\n" + "\n".join(f"• {x}" for x in f.get("in_game", []))
        if n.get("metric"):
            body += f"\n📈 {n['metric']}: {n.get('now', '?')} → {n.get('goal', '?')}"
        roles = f" · {', '.join(p['roles'])}" if p.get("roles") else ""
        out.append({"title": _cut(f"{p['name']}{roles}: {f['focus']}", 256), "description": _cut(body, 4000), "color": TEAL})
    if out:
        out[-1]["footer"] = {"text": f"{team_name} · week {week} · Nexus"}
    return out


def drills_embeds(team_name: str, week: str, tw: dict) -> list[dict]:
    """4.67: the team's drill week (stats.drills.team_week) as one embed."""
    from .stats.drills import change_text, drill_name
    lines = []
    for p in tw.get("players") or []:
        if not p["sessions"]:
            continue
        line = f"**{p['name']}**: {p['sessions']} {'session' if p['sessions'] == 1 else 'sessions'}, {p['reps']} reps, " \
               f"{p['days']} {'day' if p['days'] == 1 else 'days'}"
        if p.get("best"):
            line += f"\n  ↗ {drill_name(p['best'])}: {change_text(p['best'])}"
        lines.append(line)
    if not lines:
        lines.append("Nobody drilled this week. Practice › Aim on maps has a 10-minute warm-up.")
    top = tw.get("top")
    if top:
        lines.append(f"\n🏆 **Biggest step**: {top['name']}, {drill_name(top['drill'])}: {change_text(top['drill'])}")
    from .stats.drillgoals import text as goal_text            # 4.70: goals reached this week
    reached = [(p["name"], x) for p in tw.get("players") or [] for x in p.get("goals_reached") or []]
    if reached:
        lines.append("\n🎯 **Goals reached**: " + "; ".join(f"{n}, {goal_text(x)}" for n, x in reached))
    if tw.get("idle") and len(tw["idle"]) < len(tw.get("players") or []):
        lines.append(f"\nNo drills yet this week: {', '.join(tw['idle'])}. The warm-up takes 10 minutes.")
    f = tw.get("focus")
    if f:
        lines.append(f"\n🗺️ **Map focus: {f['map']}**: {f['sessions']} of this week's sessions were on it."
                     + (f" Nobody played these there yet: {', '.join(f['missing'])}." if f.get("missing") else ""))
    return [{"title": _cut(f"{team_name}: drills this week", 256), "description": _cut("\n".join(lines), 4000),
             "color": TEAL, "footer": {"text": f"{team_name} · week {week} · Nexus"}}]
