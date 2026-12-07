"""4.92: the team's reminders (stats/reminders.py): the list and form on Premier › Availability, "send now", and the
tick that sends them (every 5 minutes, with the other ticks). Anyone in the team can add one; the owner or whoever
added it can switch it off, change or remove it. Discord goes to the team's webhook; "app" goes to the bell of each
player's account (and from there push and the Nexus app's Windows notifications)."""
from __future__ import annotations

import secrets
from datetime import datetime

from flask import abort, flash, g, redirect, request, url_for

from ..stats import reminders as rm

AHEAD_DAYS = 16                     # reminders reach up to two weeks ahead ("14 days before")


def register(app, store, get_team) -> None:
    ext = app.extensions["nexus"]

    def rems_of(t) -> list[dict]:
        return [r for r in t.sync_info.get("reminders") or [] if isinstance(r, dict) and r.get("id")]

    def cols_of(t, ahead: int = AHEAD_DAYS) -> list[dict]:
        return ext["avail_cols"](t, None, ahead) if ext.get("avail_cols") else []

    def page(t) -> dict:
        """What Premier › Availability shows: [{…reminder, text, next (headline and when)}], presets, kinds."""
        now = datetime.now()
        cols = cols_of(t)
        out = []
        for r in rems_of(t):
            nx = rm.next_for(r, cols, now)
            out.append({**r, "describe": rm.describe(r), "next": f"{rm.headline(nx[0])}: goes out {nx[1].strftime('%a %d.%m. %H:%M')}"
                        if nx else "", "mine": r.get("by") == g.user.id})
        return {"rows": out, "presets": rm.PRESETS, "kinds": rm.KINDS, "who": rm.WHO, "max": rm.MAX,
                "again": rm.AGAIN_HOURS, "again_max": rm.AGAIN_MAX,
                "discord": bool(t.discord_info.get("prep_url") or t.discord_info.get("focus_url")
                                or (ext.get("discord_ready") and ext["discord_ready"](t))),
                "bot": bool(ext.get("discord_ready") and ext["discord_ready"](t))}

    def users_by_pid(t, members: list[dict]) -> dict[int, int]:
        """pid -> the account that is that player (linked on the team page, or by in-game name)."""
        from .availability import find_me
        out = {}
        for u in store.users():
            if u.disabled:
                continue
            if t.owner_id != u.id and not store.has_team_access(t.id, u.id):
                continue
            pid = find_me(members, u.id, u.display_name or "")
            if pid is not None:
                out.setdefault(pid, u.id)
        return out

    def send(t, rem: dict, col: dict, site: str) -> dict:
        """Send one reminder for one day. -> {discord: bool, app: number of people, people: n}"""
        from . import push
        sums, members, _ = ext["avail_sums"](t, [col])
        s = sums[0]
        md = t.sync_info.get("matchday") or {}                 # 5.70: who tapped "I'm here" today
        s = dict(s, ready=md.get("ready") or [] if md.get("day") == col.get("date") else [])
        people = rm.who_of(rem, s, members)
        out = {"discord": False, "app": 0, "people": len(people)}
        if not people:
            return out
        today = datetime.now().date()
        path = url_for("team_availability", tid=t.id, w=rm.week_offset(col, today))
        line = ext["avail_line"](s) if ext.get("avail_line") else ""
        if "discord" in rem.get("to", []):
            hook = t.discord_info.get("prep_url") or t.discord_info.get("focus_url")
            bot = bool(ext.get("discord_ready") and ext["discord_ready"](t))
            if hook or bot:
                from ..discord import post as dpost
                from ..discordbot import buttons, role_ping
                text, ping = rm.discord_text(rem, col, s, people, {m["pid"]: m["discord_id"] for m in members
                                                                   if m.get("discord_id")}, t.name,
                                             (site + path) if site else "", line)
                role = role_ping(t.discord_info.get("role_id")) if rem.get("who") == "all" else ""
                roles = [t.discord_info["role_id"]] if role else None
                if role:                                         # 4.98: "everyone": the team's role
                    text = f"{role} {text}"
                try:
                    if bot:                                      # 4.98: with Yes / Maybe / No to press
                        ext["discord_send"](t, text, [] if rem.get("who") == "late" else [buttons(t.id, col["day"])], mentions=ping, roles=roles)
                    else:
                        dpost(hook, text, mentions=ping, roles=roles)
                    out["discord"] = True
                except Exception:
                    app.logger.exception("reminder to Discord")
        if "app" in rem.get("to", []):
            title, body = rm.app_text(rem, col, t.name, line)
            ids = users_by_pid(t, members)
            for m in people:
                uid = ids.get(m["pid"])
                if uid is not None:
                    push.send(store, uid, title, body, url=path, tag=f"rem-{rem['id']}", kind="reminder",
                              actions=[{"action": "yes", "title": "Yes"}, {"action": "maybe", "title": "Maybe"},
                                       {"action": "no", "title": "No"}],             # 5.53: answer from the notification
                              act={"url": f"/api/teams/{t.id}/availability", "day": col["day"], "ok": "Saved"})
                    out["app"] += 1
        return out

    def tick(now: datetime | None = None) -> list[str]:
        now = now or datetime.now()
        site = (store.get("site_url") or "").rstrip("/")
        done = []
        for t in store.all_teams():
            rems = rems_of(t)
            if not rems:
                continue
            try:
                cols = cols_of(t)
            except Exception:
                app.logger.exception("reminder days")
                continue
            info = t.sync_info
            sent = dict(info.get("reminders_sent") or {})
            pairs = rm.due(rems, cols, now, sent)
            if not pairs:
                continue
            for r, c in pairs:                                     # mark first: never twice, even if sending fails
                rm.mark(sent, r, c, now)
            info["reminders_sent"] = rm.prune(sent, now.date())
            store.update_team(t.id, sync=info)
            with app.test_request_context(base_url=site or "http://localhost"):
                for r, c in pairs:
                    try:
                        send(t, r, c, site)
                        done.append(rm.key(r, c))
                    except Exception:
                        app.logger.exception("team reminder")
        return done

    @app.post("/teams/<int:tid>/premier/reminders")
    def team_reminders(tid: int):
        t = get_team(tid)
        f = request.form
        back = redirect(url_for("team_availability", tid=tid) + "#reminders")
        rems = rems_of(t)
        rid = f.get("id") or ""
        r = next((x for x in rems if x["id"] == rid), None)
        if rid and r is None:
            abort(404)
        if r is not None and not (g.team_owner or r.get("by") == g.user.id):
            abort(403)
        info = t.sync_info
        action = f.get("action") or "save"
        if action == "delete":
            info["reminders"] = [x for x in rems if x["id"] != rid]
            store.update_team(tid, sync=info)
            flash("Reminder removed.", "ok")
            return back
        if action == "toggle":
            r["off"] = not r.get("off")
            info["reminders"] = rems
            store.update_team(tid, sync=info)
            flash("Reminder paused." if r["off"] else "Reminder on again.", "ok")
            return back
        if action == "now":
            nx = rm.next_for(r, cols_of(t), datetime.now())
            if not nx:
                flash("Nothing coming up for this reminder in the next two weeks.", "error")
                return back
            res = send(t, r, nx[0], (store.get("site_url") or request.host_url).rstrip("/"))
            what = rm.headline(nx[0])
            if not res["people"]:
                flash(f"Nobody to remind for {what} ({rm.WHO[r['who']]}: none).", "ok")
            elif res["discord"] or res["app"]:
                where = [x for x in ("Discord" if res["discord"] else "", f"{res['app']} in the app" if res["app"] else "") if x]
                flash(f"Sent for {what}: {' and '.join(where)}.", "ok")
            else:
                flash("Nobody could be reached: add the Discord webhook (team ⚙ Settings) or link the players to their "
                      "accounts.", "error")
            return back
        if f.get("preset") not in (None, ""):
            try:
                pre = dict(rm.PRESETS[int(f["preset"])])
            except (ValueError, IndexError):
                abort(400)
            pre.pop("label", None)
            pre["to"] = ["discord", "app"]
            new = rm.clean(pre)
        else:
            new = rm.clean(f)
        if new is None:
            flash("Pick at least one kind of day and where it goes (Discord or the app).", "error")
            return back
        if r is not None:                                          # changed: keeps its id and what was sent
            new.update(id=r["id"], by=r.get("by"), off=r.get("off", False))
            info["reminders"] = [new if x["id"] == rid else x for x in rems]
            flash("Reminder saved.", "ok")
        else:
            if len(rems) >= rm.MAX:
                flash(f"That's {rm.MAX} reminders already: remove one first.", "error")
                return back
            new.update(id=secrets.token_hex(4), by=g.user.id)
            info["reminders"] = rems + [new]
            flash(f"Reminder added: {rm.describe(new)}.", "ok")
        store.update_team(tid, sync=info)
        return back

    ext["reminders_page"] = page
    ext["reminders_tick"] = tick
    ext.setdefault("ticks", []).append(tick)
