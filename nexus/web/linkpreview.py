"""5.61: link previews. When a Nexus link is pasted into Discord (or WhatsApp, Teams…), the preview shows the page's
title, a line about it and the Nexus icon, read from Open Graph tags in the page's head. Public pages (a player's
card, shared strats, a shared report) say what's on them; every other page only says "Nexus" (Discord can't log in,
so it never sees more than the login page)."""
from __future__ import annotations

from markupsafe import Markup, escape

from flask import request, url_for

SITE = "Nexus"
DEFAULT = "The AI Valorant coach for your team: reports, strats, practice and Premier, on your own server."


def og_meta(title: str = "", description: str = "", url: str = "") -> Markup:
    """The Open Graph and Twitter tags for a page (escaped)."""
    title = " ".join(str(title or SITE).split())[:120]
    desc = " ".join(str(description or DEFAULT).split())[:300]
    try:
        url = url or (request.url if request.method == "GET" else "")
        image = url_for("static", filename="icons/apple-touch-icon.png", _external=True)
    except RuntimeError:                                   # outside a request (a report written in the background)
        image = ""
    tags = [("property", "og:site_name", SITE), ("property", "og:type", "website"), ("property", "og:title", title),
            ("property", "og:description", desc), ("name", "description", desc), ("name", "twitter:card", "summary"),
            ("name", "twitter:title", title), ("name", "twitter:description", desc)]
    if url:
        tags.append(("property", "og:url", url))
    if image:
        tags += [("property", "og:image", image), ("name", "twitter:image", image)]
    return Markup("\n".join(f'<meta {k}="{escape(n)}" content="{escape(v)}">' for k, n, v in tags))


def card_text(p, s: dict) -> str:
    """A player card in one line: "Jett main · 1.12 K/D · 231 ACS · 31 of 60 won"."""
    if not s or not s.get("games"):
        return f"{p.name}#{p.tag} on Nexus: no games yet."
    parts = []
    if s.get("agent"):
        parts.append(f"{s['agent']} main")
    if s.get("kd") is not None:
        parts.append(f"{s['kd']} K/D")
    if s.get("acs"):
        parts.append(f"{round(s['acs'])} ACS")
    parts.append(f"{s.get('wins', 0)} of {s['games']} won")
    return " · ".join(parts)


def into_html(html: str, title: str, description: str, url: str = "") -> str:
    """The tags put into a whole page that isn't one of our templates (a shared report)."""
    tags = og_meta(title, description, url)
    i = html.find("</head>")
    return html[:i] + str(tags) + "\n" + html[i:] if i >= 0 else html


def register(app) -> None:
    app.jinja_env.globals["og_meta"] = og_meta
