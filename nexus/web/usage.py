"""5.77: Settings › Usage (stats/usage.py): which pages your team actually opens. Counted in memory and written once
a minute at most; page views (GET, signed in, a page, not the API), and since the freeze also the Windows app's
requests and the Discord bot's commands and buttons (web/discordbot.py calls ext["usage_count"])."""
from __future__ import annotations

import datetime as dt
import json
import threading
import time

from flask import abort, g, render_template, request

from ..stats import usage as us

KEY = "usage_counts"
_lock = threading.Lock()


def register(app, store) -> None:
    buf: dict = {}
    last = [0.0]

    def flush(force: bool = False) -> None:
        if not buf or (not force and time.time() - last[0] < 60):
            return
        with _lock:
            try:
                data = json.loads(store.get(KEY) or "{}")
            except ValueError:
                data = {}
            for day, eps in buf.items():
                for ep, (n, who) in eps.items():
                    e = data.setdefault(day, {}).setdefault(ep, [0, []])
                    if not isinstance(e[1], list):
                        e[1] = []
                    e[0] += n
                    e[1] = sorted(set(e[1]) | set(who))
            buf.clear()
            store.set(KEY, json.dumps(us.compact(data, dt.date.today().isoformat())))
            last[0] = time.time()

    def count(key: str, who) -> None:
        """One use of `key` by `who` (a Nexus user id, or a Discord user id for the bot). Never raises."""
        try:
            with _lock:
                us.add(buf, dt.date.today().isoformat(), key, who)
            flush()
        except Exception:                                    # noqa: BLE001 (never break a request for a counter)
            pass

    @app.after_request
    def _count(resp):
        try:
            user = getattr(g, "user", None)
            if not (request.endpoint and user):
                return resp
            if (request.method == "GET" and resp.status_code == 200
                    and not request.path.startswith(("/api/", "/static/")) and resp.mimetype == "text/html"):
                count(request.endpoint, user.id)
            elif request.path.startswith("/api/companion/") and 200 <= resp.status_code < 300:
                key = us.app_key(request.endpoint)                # the Windows app (its own device key)
                if key:
                    count(key, user.id)
        except Exception:                                    # noqa: BLE001 (never break a page for a counter)
            pass
        return resp

    @app.get("/settings/usage")
    def settings_usage():
        if not g.user.is_admin:
            abort(403)
        flush(force=True)
        try:
            data = json.loads(store.get(KEY) or "{}")
        except ValueError:
            data = {}
        n = 30 if request.args.get("days") != "7" else 7
        days = [(dt.date.today() - dt.timedelta(days=i)).isoformat() for i in range(n)]
        cmds = []
        if store.get("discord_bot_token"):                   # the bot's commands only count as unused if there is a bot
            from .. import discordbot as db
            cmds = [c["name"] for c in db.COMMANDS]
        endpoints = [r.endpoint for r in app.url_map.iter_rules() if "GET" in (r.methods or ())]
        since = us.counting_since(data)
        return render_template("settings_usage.html", rows=us.table(data, days), unused=us.unused(data, days, cmds), n=n,
                               cut=us.cut_list(data, days, endpoints), pages=len(us.pages(endpoints)), since=since,
                               full=bool(since) and since <= days[-1], sources=coaching_sources())

    def coaching_sources(limit: int = 300) -> dict:
        """Where the positions in the last coaching reports came from: the replay file, the VOD minimap or nothing
        (match data only). Decides whether the minimap tracking (video/) is still needed."""
        from collections import Counter
        out = Counter()
        jobs = sorted(store.jobs_with_status("done"), key=lambda j: j.created_at or "", reverse=True)[:limit]
        for j in jobs:
            p = store.resolve(j.json_path) if j.json_path else None
            if not p:
                continue
            try:
                with open(p, encoding="utf-8") as f:
                    meta = json.load(f).get("meta") or {}
            except (OSError, ValueError):
                continue
            out[meta.get("positions") or "none"] += 1
        return {"n": sum(out.values()), "replay": out["replay"], "vod": out["vod"], "none": out["none"]}
    app.extensions["nexus"]["usage_flush"] = flush
    app.extensions["nexus"]["usage_count"] = count
