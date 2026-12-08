"""4.98: Nexus as a Discord app (nexus/discordbot.py): the interactions endpoint, the slash commands, the Yes / Maybe /
No buttons, and sending through the bot. Settings › Discord app (admin): application ID, public key, bot token. Team ⚙
Settings › Discord bot: the server (guild) ID, the bot's channel, the team's role; *Save and set up the commands*
registers /next, /availability, /strat, /prep and /me (5.7) on that server."""
from __future__ import annotations

import json
import secrets
import time

import requests
from flask import g, abort, flash, jsonify, redirect, request, url_for

from .. import discordbot as db
from ..stats import usage as us

PENDING_S = 900                    # 5.7: an answer pressed before linking waits this long for "Which player are you?"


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
        call("POST", f"/channels/{t.discord_info['channel_id']}/messages", in_lang(t, body))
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
        if private and kind == db.MESSAGE:              # an update keeps the message's own flags
            data["flags"] = db.EPHEMERAL
        return jsonify(type=kind, data=data)

    def vote_msg(t, team_id: str) -> dict:
        pj = ext["premier"]
        info = (pj.scout_index(t.id).get("teams") or {}).get(team_id) or {}
        votes = ((t.sync_info.get("veto_votes") or {}).get(team_id) or {}).get("votes") or {}
        pool = list(t.map_list) or sorted({m for m in (info.get("maps") or {})})
        bans: dict[str, int] = {}
        for v in votes.values():
            for m in v.get("bans") or []:
                bans[m] = bans.get(m, 0) + 1
        link = site() + url_for("team_scouted", tid=t.id, team_id=team_id) + "#veto"
        return db.vote_message(t.id, team_id, f"{info.get('name', '?')}#{info.get('tag', '')}", pool, bans, len(votes), link)

    def vote_press(t, inter: dict):
        """5.69: a ban button of /vote: saved as that player's veto vote (the same as on the opponent's page)."""
        v = db.parse_vote((inter.get("data") or {}).get("custom_id"))
        if v is None or v[0] != t.id:
            return reply("That button isn't from this team.", private=True)
        _tid, team_id, m = v
        members, _rows = ext["avail_members"](t)
        me = next((x for x in members if str(x.get("discord_id") or "") == db.user_of(inter)), None)
        p = store.profile(me["pid"]) if me else None
        if p is None:
            return reply("Link yourself first with /me, then vote.", private=True)
        fresh = store.team(t.id)
        info = fresh.sync_info
        vv = info.setdefault("veto_votes", {}).setdefault(team_id, {"votes": {}})
        mine = vv["votes"].get(str(p.owner_id)) or {"bans": [], "pick": ""}
        mine["bans"] = db.toggle_ban(list(mine.get("bans") or []), m)
        if mine["pick"] in mine["bans"]:
            mine["pick"] = ""
        if mine["bans"] or mine["pick"]:
            vv["votes"][str(p.owner_id)] = mine
        else:
            vv["votes"].pop(str(p.owner_id), None)
        store.update_team(t.id, sync=info)
        msg = vote_msg(store.team(t.id), team_id)
        return jsonify(type=db.UPDATE, data=msg)

    def press(t, inter: dict):
        """Yes / Maybe / No: saved for whoever pressed it, the message shows the new counts."""
        b = db.parse_button((inter.get("data") or {}).get("custom_id"))
        if b is None or b[0] != t.id:
            return reply("That button isn't from this team.", private=True)
        _tid, day, state = b
        members, _rows = ext["avail_members"](t)
        uid = db.user_of(inter)
        me = next((m for m in members if str(m.get("discord_id") or "") == uid), None)
        msg_in = inter.get("message") or {}
        keys = [db.parse_button(c.get("custom_id"))[1] for row in msg_in.get("components") or []
                for c in row.get("components") or [] if db.parse_button(c.get("custom_id"))]
        keys = list(dict.fromkeys(keys)) or [day]
        head = (msg_in.get("content") or "").split("\n", 1)[0]
        if me is None:                                     # 5.7: who are you? (once; the answer is kept meanwhile)
            nonce = secrets.token_hex(4)
            _prune()
            pending[nonce] = {"at": time.time(), "tid": t.id, "day": day, "state": state, "keys": keys, "head": head,
                              "channel_id": str(inter.get("channel_id") or ""), "message_id": str(msg_in.get("id") or "")}
            return ask_who(t, inter, members, nonce)
        store.set_availability(t.id, me["pid"], day, state, "", t.owner_id)
        msg = days_msg(t, keys, head)
        return jsonify(type=db.UPDATE, data={k: msg[k] for k in ("content", "components", "allowed_mentions")})

    # ------------------------------------------------------------------ 5.7: players link themselves
    pending: dict[str, dict] = {}                          # answer key -> the button someone pressed before linking

    def _prune() -> None:
        for k in [k for k, v in pending.items() if time.time() - v["at"] > PENDING_S]:
            pending.pop(k, None)

    def days_msg(t, keys: list[str], head: str) -> dict:
        cols = [c for c in ext["avail_cols"](t, None, 21) if c["day"] in keys]
        sums, _m, _ = ext["avail_sums"](t, cols)
        return db.days_message(t.name, sums, t.id, avail_link(t), head)

    def has_role(t, inter: dict) -> bool:
        """With a team role set, only people who have it can link themselves (not anyone else on the server)."""
        role = db.snowflake(t.discord_info.get("role_id"))
        return not role or role in [str(r) for r in (inter.get("member") or {}).get("roles") or []]

    def free_players(members: list[dict]) -> list[dict]:
        return [m for m in members if not m.get("discord_id")]

    def ask_who(t, inter: dict, members: list[dict], answer: str, kind: int = db.MESSAGE):
        if not has_role(t, inter):
            return reply(f"Only players with the team's role can link themselves to {t.name}. Ask the team owner for "
                         "the role, or to add your Discord ID on the team page (Premier › Availability › Discord IDs): "
                         f"{avail_link(t)}", private=True, kind=kind)
        free = free_players(members)
        if not free:
            return reply("Nexus doesn't know your Discord ID yet, and every player of the team is linked to someone "
                         "already. Ask the team owner to fix it on the team page (Premier › Availability › Discord IDs): "
                         f"{avail_link(t)}", private=True, kind=kind)
        return reply(f"Nexus doesn't know your Discord account yet. **Which player of {t.name} are you?** Pick yourself "
                     "once; after that your buttons just work." + (" Your answer is saved right after." if answer != "-"
                                                                    else ""),
                     db.who_menu(t.id, answer, free), private=True, kind=kind)

    def link(t, did: str, pid: int) -> dict | None:
        """Save the Discord ID on the player (if nobody has him yet). -> the member, or None."""
        fresh = store.team(t.id)
        ms, hit = [], None
        for m in fresh.member_list:
            m = dict(m)
            if m.get("pid") == pid and m.get("kind") in ("starter", "sub") and not m.get("discord_id"):
                m["discord_id"] = did
                hit = m
            ms.append(m)
        if hit is not None:
            store.update_team(t.id, members=ms)
        return hit

    def choose(t, inter: dict):
        """Picked in "Which player are you?": link, save the waiting answer, update the message it came from."""
        data = inter.get("data") or {}
        w = db.parse_who(data.get("custom_id"))
        if w is None or w[0] != t.id:
            return reply("That menu isn't from this team.", private=True)
        if not has_role(t, inter):
            return ask_who(t, inter, [], "-", kind=db.UPDATE)
        did = db.user_of(inter)
        members, _rows = ext["avail_members"](t)
        mine = next((m for m in members if m.get("discord_id") == did), None)
        if mine is not None:
            return reply(f"You're linked to **{mine['name']}** already. Wrong? Use /me.", private=True, kind=db.UPDATE)
        try:
            pid = int((data.get("values") or [""])[0])
        except ValueError:
            pid = -1
        name = next((m["name"] for m in members if m["pid"] == pid), "")
        if not name or link(t, did, pid) is None:
            return ask_who(t, inter, ext["avail_members"](t)[0], w[1], kind=db.UPDATE)
        app.logger.info("Discord %s linked themselves to %s (team %s)", did, name, t.id)
        text = f"✅ Linked: you're **{name}** in Nexus. Not you? /me undoes it."
        _prune()
        p = pending.pop(w[1], None) if w[1] != "-" else None
        if p is not None and p["tid"] == t.id:
            store.set_availability(t.id, pid, p["day"], p["state"], "", t.owner_id)
            text += f" Saved your **{dict((s, lab) for s, lab, _ in db.STATES)[p['state']]}**."
            if p["channel_id"] and p["message_id"]:
                msg = days_msg(t, p["keys"], p["head"])
                try:                                       # the counts in the message it came from
                    call("PATCH", f"/channels/{p['channel_id']}/messages/{p['message_id']}",
                         {k: msg[k] for k in ("content", "components", "allowed_mentions")})
                except RuntimeError as e:
                    app.logger.warning("Discord: couldn't update the message: %s", e)
        return reply(text, [], private=True, kind=db.UPDATE)

    def unlink(t, inter: dict):
        did = db.user_of(inter)
        fresh = store.team(t.id)
        ms = [{k: v for k, v in m.items() if not (k == "discord_id" and str(v) == did)} for m in fresh.member_list]
        store.update_team(t.id, members=ms)
        return ask_who(t, inter, ext["avail_members"](t)[0], "-", kind=db.UPDATE)

    def me_command(t, inter: dict):
        members, _rows = ext["avail_members"](t)
        mine = next((m for m in members if m.get("discord_id") == db.user_of(inter)), None)
        if mine is not None:
            return reply(f"You're linked to **{mine['name']}**" + (f" ({mine['riot_id']})" if mine.get("riot_id") else "")
                         + f" in {t.name}.", db.unlink_button(t.id), private=True)
        return ask_who(t, inter, members, "-")

    def command(t, inter: dict):
        data = inter.get("data") or {}
        name = data.get("name")
        if name in ("next", "availability"):
            sums, _m = coming(t, 1 if name == "next" else 5)
            if not sums:
                return reply("Nothing coming up in the next three weeks.", private=True)
            msg = db.days_message(t.name, sums, t.id, avail_link(t), "⏭️ **Next up**" if name == "next" else "")
            return jsonify(type=db.MESSAGE, data=msg)
        if name == "me":
            return me_command(t, inter)
        if name == "today":                                   # 5.67: the daily 10 minutes
            import datetime as _dt
            from ..stats import routine as rt
            from ..stats import stratbook as sbk
            try:
                mp = ext["week_map"](t) if "week_map" in ext and t.premier_info.get("tag") else None
            except Exception:                                 # noqa: BLE001
                mp = None
            mp = mp or ((ext["month_map"](t) or None) if "month_map" in ext else None)        # 5.81
            mp = mp or (list(t.map_list)[0] if t.map_list else None)
            try:
                s = ext["week_strat"](t) if "week_strat" in ext else None
            except Exception:                                 # noqa: BLE001
                s = None
            calls = (sbk.card(s).get("calls") or []) if s else []
            members, _rows = ext["avail_members"](t)
            mine = next((m for m in members if m.get("discord_id") == db.user_of(inter)), None)
            link = site() + (url_for("today", pid=mine["pid"]) if mine and mine.get("pid") else url_for("team_practice", tid=t.id))
            return reply(db.today_text(t.name, rt.routine(_dt.date.today(), mp, s, calls), link))
        if name == "stats":                                   # 5.83
            members, _rows = ext["avail_members"](t)
            mine = next((m for m in members if m.get("discord_id") == db.user_of(inter)), None)
            p = store.profile(mine["pid"]) if mine else None
            if p is None:
                return reply("Link yourself first with /me.", private=True)
            sr = ext["stats"]
            return reply(db.stats_text(p.name, sr.games(p.id).rows(), site() + url_for("stats", pid=p.id)))
        if name == "lineup":                                  # 5.83
            mp = db.option(data, "map").strip().lower()
            ag = db.option(data, "agent").strip().lower()
            m = next((x for x in t.map_list if x.lower().startswith(mp)), "") if mp else ""
            if not m:
                return reply(f"No map “{mp}” in the pool.", private=True)
            rows = [r for r in store.lineups(t.id, m) if not ag or r["agent"].lower().startswith(ag)]
            return reply(db.lineup_text(rows, m, rows[0]["agent"] if ag and rows else ag, lambda x: site() + url_for("team_lineups", tid=t.id, map=x)))
        if name == "strat":
            from ..stats import stratbook as sbk
            q = db.option(data, "name").lower().strip()
            rows = [s for s in store.strats(t.id) if q and q in s["name"].lower()]
            if not rows:
                return reply(f"No strat called “{q}”.", private=True)
            s = store.strat(rows[0]["id"]) or {}
            s = {**rows[0], "data": s.get("data") if isinstance(s.get("data"), dict) else {}}
            link = site() + url_for("strat_edit", tid=t.id, sid=s["id"])
            text = db.strat_text(s, sbk.card(s), link)
            text += f"\n▶ In 3D (walk it, play it step by step): <{site()}{url_for('strat_3d', tid=t.id, sid=s['id'])}>"    # 5.69
            return reply(text)
        if name == "vote":                                   # 5.69: the map bans, voted with buttons
            q = db.option(data, "opponent").lower().strip()
            pj = ext.get("premier")
            teams = ((pj.scout_index(t.id).get("teams") or {}) if pj else {})
            hit = next((x for x in teams.values() if q and (q in str(x.get("name", "")).lower() or q == str(x.get("tag", "")).lower())), None)
            if hit is None or not db.VOTE.match(f"vb:{t.id}:{hit['id']}:Ascent"):
                return reply(f"No scouted team called “{q}”. Scout them under Premier first.", private=True)
            return jsonify(type=db.MESSAGE, data=vote_msg(t, hit["id"]))
        if name == "prep":
            q = db.option(data, "opponent").lower().strip()
            boards = [b for b in ext["prepared"](t.id) if q and (q in b["team"].lower() or q == b["tag"].lower())]
            if not boards:
                return reply(f"No boards prepared against “{q}”. Scout them under Premier first.", private=True)
            first = boards[0]["team_id"]
            boards = [b for b in boards if b["team_id"] == first]
            return reply(db.prep_text(boards[0]["team"], boards, site()))
        return reply("Nexus doesn't know that command.", private=True)

    def commands_tick() -> list[str]:
        """5.7: when Nexus has new commands (/me), register them again on each linked server, once."""
        if not ready():
            return []
        want = db.commands_hash()
        done = []
        for t in store.all_teams():
            gid = db.snowflake(t.discord_info.get("guild_id"))
            if not gid or store.get(f"discord_cmds:{gid}") == want:
                continue
            try:
                call("PUT", f"/applications/{cfg()['app_id']}/guilds/{gid}/commands", db.COMMANDS)
                store.set(f"discord_cmds:{gid}", want)
                done.append(gid)
            except RuntimeError as e:
                app.logger.warning("Discord commands for server %s: %s", gid, e)
        return done
    ext.setdefault("ticks", []).append(commands_tick)
    ext["discord_commands_tick"] = commands_tick

    # ------------------------------------------------------------------ 5.13: German, and the check-in after a match
    def in_lang(t, data: dict) -> dict:
        if (t.discord_info or {}).get("bot_lang") != "de":
            return data
        from .. import i18n
        cat = i18n.catalog("de")
        return db.localize(data, cat.text)

    @app.after_request
    def _discord_lang(resp):
        t = getattr(g, "discord_team", None)
        if t is None or request.endpoint != "discord_interactions" or (t.discord_info or {}).get("bot_lang") != "de":
            return resp
        try:
            body = json.loads(resp.get_data())
            if isinstance(body.get("data"), dict):
                body["data"] = in_lang(t, body["data"])
                resp.set_data(json.dumps(body))
        except ValueError:
            pass
        return resp

    def checkin_press(t, inter: dict):
        from ..stats import checkins as ck
        p = db.parse_checkin((inter.get("data") or {}).get("custom_id"))
        if p is None or p[0] != t.id:
            return reply("That button isn't from this team.", private=True)
        _tid, day, field, val = p
        members, _rows = ext["avail_members"](t)
        me = next((m for m in members if m.get("discord_id") == db.user_of(inter)), None)
        if me is None:
            return reply("Nexus doesn't know your Discord account yet: type /me once, then press again.", private=True)
        sr = ext["stats"]
        key = f"day:{day}"
        cur = (ck.load(sr.team_dir(t.id)).get(key) or {}).get(str(me["pid"])) or {}
        comms = val if field == "comms" else cur.get("comms")
        mood = val if field == "mood" else cur.get("mood")
        ck.record(sr.team_dir(t.id), key, me["pid"], cur.get("caller") or None, comms, mood, cur.get("note") or "")
        return reply(f"Saved: comms {comms or '–'}, mood {mood or '–'}. Thanks!", private=True)

    def checkin_tick() -> list[str]:
        """After each of the team's match days (2 hours after the start), once: the check-in message."""
        from datetime import datetime, timedelta
        if not ready():
            return []
        done = []
        now = datetime.now()
        for t in store.all_teams():
            info = t.discord_info or {}
            if not info.get("checkin_ask") or not ready(t):
                continue
            try:
                cols = [c for c in ext["avail_cols"](t, now.date() - timedelta(days=1), 2)
                        if c["kind"] == "match" and c.get("ours") and c.get("time")]
            except Exception:                              # noqa: BLE001
                continue
            for c in cols:
                try:
                    start = datetime.fromisoformat(f"{c['date']}T{c['time']}")
                except (KeyError, ValueError):
                    continue
                key = f"discord_checkin:{t.id}:{c['date']}"
                if not (start + timedelta(hours=2) <= now <= start + timedelta(hours=14)) or store.get(key):
                    continue
                store.set(key, "1")
                msg = db.checkin_message(t.name, t.id, c["date"], f"{c.get('what') or 'Match'} {c.get('label') or c['date']}")
                try:
                    send(t, msg["content"], msg["components"])
                    done.append(f"{t.id}:{c['date']}")
                except RuntimeError as e:
                    app.logger.warning("Discord check-in: %s", e)
        return done
    ext.setdefault("ticks", []).append(checkin_tick)
    ext["discord_checkin_tick"] = checkin_tick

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
        key = us.discord_key(inter)                          # freeze: Settings › Usage counts the bot too
        if key and "usage_count" in app.extensions["nexus"]:
            app.extensions["nexus"]["usage_count"](key, "d" + (db.user_of(inter) or "?"))
        t = team_of(inter)
        g.discord_team = t                                 # 5.13: answers in the team's language (after_request)
        if t is None:
            return reply("This Discord server isn't linked to a Nexus team: set its server ID under the team's ⚙ Settings.",
                         private=True)
        try:
            if inter.get("type") == db.COMPONENT:
                cid = str((inter.get("data") or {}).get("custom_id") or "")
                if cid.startswith("who:"):
                    return choose(t, inter)
                if cid == f"me:{t.id}:unlink":
                    return unlink(t, inter)
                if cid.startswith("ci:"):
                    return checkin_press(t, inter)
                if cid.startswith("vb:"):                     # 5.69
                    return vote_press(t, inter)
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
        if "bot_lang" in f:                                # 5.13
            info["bot_lang"] = "de" if f.get("bot_lang") == "de" else "en"
            info["checkin_ask"] = bool(f.get("checkin_ask"))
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
                    store.set(f"discord_cmds:{info['guild_id']}", db.commands_hash())
                    if ready(t):
                        send(t, f"✅ Nexus is here for **{t.name}**: /next, /availability, /strat, /prep, and buttons to answer. "
                             "New here? Type /me once to link your Discord account to your player.")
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
