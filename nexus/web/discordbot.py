"""4.98: Nexus as a Discord app (nexus/discordbot.py): the interactions endpoint, the slash commands, the Yes / Maybe /
No buttons, and sending through the bot. Settings › Discord app (admin): application ID, public key, bot token. Team ⚙
Settings › Discord bot: the server (guild) ID, the bot's channel, the team's role; *Save and set up the commands*
registers /next, /availability, /strat and /prep on that server."""
from __future__ import annotations

import json

import requests
from flask import abort, flash, jsonify, redirect, request, url_for

from .. import discordbot as db


def register(app, store, get_team) -> None:
    ext = app.extensions["nexus"]

    def cfg() -> dict:
        return {"app_id": store.get("discord_app_id") or "", "public_key": store.get("discord_public_key") or "",
                "token": store.get("discord_bot_token") or ""}

    def ready(t=None) -> bool:
        c = cfg()
        if not (c["app_id"] and c["public_key"] and c["token"]):
            return False
        return t is None or bool(db.snowflake(t.discord_info.get("channel_id")))

    def call(method: str, path: str, body=None) -> requests.Response:
        try:
            r = requests.request(method, db.API + path, json=body, timeout=10,
                                 headers={"Authorization": f"Bot {cfg()['token']}", "User-Agent": "Nexus (valcoach, 4.98)"})
        except requests.RequestException as e:
            raise RuntimeError(f"Could not reach Discord ({e.__class__.__name__})") from None
        if r.status_code >= 400:
            try:
                msg = r.json().get("message") or r.text[:200]
            except ValueError:
                msg = r.text[:200]
            raise RuntimeError(f"Discord said {r.status_code}: {msg}")
        return r

    def send(t, content: str, components: list | None = None, mentions: list[str] | None = None,
             roles: list[str] | None = None) -> bool:
        """Post through the bot into the team's channel. False if the bot isn't set up for the team."""
        if not ready(t):
            return False
        body = {"content": content[:2000], "allowed_mentions": {"parse": [], "users": (mentions or [])[:100],
                                                                "roles": (roles or [])[:100]}}
        if components:
            body["components"] = components[:5]
        call("POST", f"/channels/{t.discord_info['channel_id']}/messages", body)
        return True
    ext["discord_send"] = send
    ext["discord_ready"] = ready

    def site() -> str:
        return (store.get("site_url") or request.host_url).rstrip("/")

    def avail_link(t) -> str:
        return site() + url_for("team_availability", tid=t.id)

    def coming(t, n: int = 5) -> tuple[list[dict], list[dict]]:
        """The next days worth asking about: your match days, events, team practice (not other teams' days)."""
        cols = [c for c in ext["avail_cols"](t, None, 21) if c["kind"] != "match" or c.get("ours")]
        cols = [c for c in cols if c["kind"] != "practice"][:n]
        sums, members, _ = ext["avail_sums"](t, cols)
        return sums, members

    def ask_days(t, head: str = "") -> bool:
        """The next days with buttons, through the bot."""
        sums, _m = coming(t)
        if not sums:
            return False
        msg = db.days_message(t.name, sums, t.id, avail_link(t), head)
        return send(t, msg["content"], msg["components"])
    ext["discord_ask"] = ask_days

    def team_of(inter: dict):
        """The team of the Discord server (and channel, when one server has several teams)."""
        gid, cid = str(inter.get("guild_id") or ""), str(inter.get("channel_id") or "")
        hits = [t for t in store.all_teams() if gid and t.discord_info.get("guild_id") == gid]
        return next((t for t in hits if t.discord_info.get("channel_id") == cid), hits[0] if hits else None)

    def reply(text: str, components=None, private: bool = False, kind: int = db.MESSAGE):
        data = {"content": text[:2000], "allowed_mentions": {"parse": []}}
        if components is not None:
            data["components"] = components
        if private:
            data["flags"] = db.EPHEMERAL
        return jsonify(type=kind, data=data)

    def press(t, inter: dict):
        """Yes / Maybe / No: saved for whoever pressed it, the message shows the new counts."""
        b = db.parse_button((inter.get("data") or {}).get("custom_id"))
        if b is None or b[0] != t.id:
            return reply("That button isn't from this team.", private=True)
        _tid, day, state = b
        members, _rows = ext["avail_members"](t)
        uid = db.user_of(inter)
        me = next((m for m in members if str(m.get("discord_id") or "") == uid), None)
        if me is None:
            return reply("Nexus doesn't know your Discord ID yet: add it next to your name on the team page "
                         f"(Premier › Availability › Discord IDs): {avail_link(t)}", private=True)
        store.set_availability(t.id, me["pid"], day, state, "", t.owner_id)
        keys = [db.parse_button(c.get("custom_id"))[1] for row in (inter.get("message") or {}).get("components") or []
                for c in row.get("components") or [] if db.parse_button(c.get("custom_id"))]
        keys = list(dict.fromkeys(keys)) or [day]
        cols = [c for c in ext["avail_cols"](t, None, 21) if c["day"] in keys]
        sums, _m, _ = ext["avail_sums"](t, cols)
        head = ((inter.get("message") or {}).get("content") or "").split("\n", 1)[0]
        msg = db.days_message(t.name, sums, t.id, avail_link(t), head)
        return jsonify(type=db.UPDATE, data={k: msg[k] for k in ("content", "components", "allowed_mentions")})

    def command(t, inter: dict):
        data = inter.get("data") or {}
        name = data.get("name")
        if name in ("next", "availability"):
            sums, _m = coming(t, 1 if name == "next" else 5)
            if not sums:
                return reply("Nothing coming up in the next three weeks.", private=True)
            msg = db.days_message(t.name, sums, t.id, avail_link(t), "⏭️ **Next up**" if name == "next" else "")
            return jsonify(type=db.MESSAGE, data=msg)
        if name == "strat":
            from ..stats import stratbook as sbk
            q = db.option(data, "name").lower().strip()
            rows = [s for s in store.strats(t.id) if q and q in s["name"].lower()]
            if not rows:
                return reply(f"No strat called “{q}”.", private=True)
            s = store.strat(rows[0]["id"]) or {}
            s = {**rows[0], "data": s.get("data") if isinstance(s.get("data"), dict) else {}}
            link = site() + url_for("strat_edit", tid=t.id, sid=s["id"])
            return reply(db.strat_text(s, sbk.card(s), link))
        if name == "prep":
            q = db.option(data, "opponent").lower().strip()
            boards = [b for b in ext["prepared"](t.id) if q and (q in b["team"].lower() or q == b["tag"].lower())]
            if not boards:
                return reply(f"No boards prepared against “{q}”. Scout them under Premier first.", private=True)
            first = boards[0]["team_id"]
            boards = [b for b in boards if b["team_id"] == first]
            return reply(db.prep_text(boards[0]["team"], boards, site()))
        return reply("Nexus doesn't know that command.", private=True)

    @app.post("/api/discord/interactions")
    def discord_interactions():
        c = cfg()
        raw = request.get_data()
        if not c["public_key"] or not db.verify(c["public_key"], request.headers.get("X-Signature-Ed25519", ""),
                                                request.headers.get("X-Signature-Timestamp", ""), raw):
            return jsonify(error="bad signature"), 401
        try:
            inter = json.loads(raw)
        except ValueError:
            abort(400)
        if inter.get("type") == db.PING:
            return jsonify(type=db.PONG)
        t = team_of(inter)
        if t is None:
            return reply("This Discord server isn't linked to a Nexus team: set its server ID under the team's ⚙ Settings.",
                         private=True)
        try:
            if inter.get("type") == db.COMPONENT:
                return press(t, inter)
            if inter.get("type") == db.COMMAND:
                return command(t, inter)
        except Exception:
            app.logger.exception("Discord interaction")
            return reply("Something went wrong in Nexus (details in its log).", private=True)
        return reply("Nexus can't do that.", private=True)

    @app.post("/teams/<int:tid>/discord/bot")
    def team_discord_bot(tid: int):
        t = get_team(tid, manage=True)
        f = request.form
        info = dict(t.discord_info)
        for k in ("guild_id", "channel_id", "role_id"):
            if k in f:
                v = f.get(k, "").strip()
                if v and not db.snowflake(v):
                    flash(f"{k.replace('_', ' ').capitalize()}: the number Discord copies (right-click › Copy ID).", "error")
                    return redirect(url_for("team_settings", tid=tid) + "#discord-bot")
                info[k] = v
        store.update_team(tid, discord=info)
        t = get_team(tid, manage=True)
        if f.get("setup"):
            if not ready():
                flash("Set up the Discord app first (Settings › Discord app, by the Nexus admin).", "error")
            elif not db.snowflake(info.get("guild_id")):
                flash("Add the server ID first.", "error")
            else:
                try:
                    call("PUT", f"/applications/{cfg()['app_id']}/guilds/{info['guild_id']}/commands", db.COMMANDS)
                    if ready(t):
                        send(t, f"✅ Nexus is here for **{t.name}**: /next, /availability, /strat, /prep, and buttons to answer.")
                    flash("Commands set up on your server" + (", and a hello in the bot's channel." if ready(t) else ".")
                          + " The interactions endpoint must be set in the Discord app (see the hint).", "ok")
                except RuntimeError as e:
                    flash(str(e), "error")
        else:
            flash("Discord bot settings saved.", "ok")
        return redirect(url_for("team_settings", tid=tid) + "#discord-bot")

    @app.post("/teams/<int:tid>/premier/availability/ask")
    def team_availability_ask(tid: int):
        t = get_team(tid)
        try:
            ok = ask_days(t)
            flash("Asked in Discord: everyone can answer with the buttons." if ok else
                  "Set up the Discord bot for the team first (⚙ Settings › Discord bot), or nothing is coming up.",
                  "ok" if ok else "error")
        except RuntimeError as e:
            flash(str(e), "error")
        return redirect(url_for("team_availability", tid=tid))
