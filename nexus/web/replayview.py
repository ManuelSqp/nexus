"""Replay page (4.44): a match's replay in the 3D map, round by round, with the team's comments and the
utility check. /profiles/<pid>/replay/<match id>; for anyone who can open the player (owner or team).

The round data comes from stats/replayview.py; the map itself is the same rebuilt 3D map as Practice › 3D maps
(/api/maps3d/<map>). Comments are kept per match in data/reviews/<match id>.json, so a team reviewing a match
together sees each other's notes whichever player's page they opened it from.
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from collections import OrderedDict
from pathlib import Path

from flask import abort, g, jsonify, render_template, request, url_for

from .. import replayfile
from ..maps import AgentRegistry, MapRegistry
from ..parse import parse_match
from ..safepath import UnsafePath, safe_join, valid_match_id
from ..stats import replayview as rv
from .replays import fetch_match
from .. import atomic

MAX_COMMENT = 600
KEEP = 3                                   # matches kept lined up in memory (a replay is a few MB)
_lock = threading.Lock()
WATCH_KEEP_S = 3 * 3600                    # 5.60: a watch-together room ends this long after its last change
CLIP_MAX_BYTES = 25 * 1024 ** 2             # 5.62: a shared clip (Discord's free limit is 10 MB: clips are made smaller)
CLIP_KEEP = 40                             # clips kept per match
WATCH_IDLE_S = 20                          # a host silent this long can be replaced; a viewer this long is gone


def reviews_dir(store) -> Path:
    return Path(store.data_dir) / "reviews"


def read_comments(store, mid: str) -> list[dict]:
    try:
        return json.loads((reviews_dir(store) / f"{mid}.json").read_text())
    except (OSError, ValueError):
        return []


def _write_comments(store, mid: str, items: list[dict]) -> None:
    d = reviews_dir(store)
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f"{mid}.json.tmp"
    tmp.write_text(json.dumps(items))
    os.replace(tmp, d / f"{mid}.json")


def register(app, store, view_profile) -> None:
    cache = Path(store.data_dir) / "cache"
    replays = Path(store.data_dir) / "replays"
    ctxs: OrderedDict[str, rv.Ctx] = OrderedDict()

    def match_of(mid: str):
        if not valid_match_id(mid):                         # 5.60: only a match id, never a path (CodeQL)
            return None
        for name in (mid, mid.lower(), mid.upper()):
            try:
                f = safe_join(cache / "matches", f"{name}.json")
            except UnsafePath:
                return None
            if f.is_file():
                try:
                    return parse_match(json.loads(f.read_text()))
                except Exception:
                    return None
        return None

    def ctx(mid: str, region: str = "") -> rv.Ctx | None:
        mid = mid.lower()
        with _lock:
            if mid in ctxs:
                c = ctxs[mid]
                game = app.extensions["nexus"].get("game")
                stale = c.game is None and game is not None and c.mi is not None and game.meta(c.match.map_name)
                if not stale:                            # 4.48: built from the game's files since: line it up again
                    ctxs.move_to_end(mid)
                    return c
                ctxs.pop(mid)
        try:
            if not replayfile.has_replay(replays, mid):      # also refuses anything that isn't a match id
                return None
        except replayfile.ReplayError:
            return None
        m = match_of(mid)
        if m is None and fetch_match(store, mid, region):    # 4.47: Customs aren't in the stats import
            m = match_of(mid)
        if m is None:
            return None
        try:
            data = replayfile.load(replays, mid)
        except replayfile.ReplayError:
            return None
        if not data:
            return None
        try:
            mi = MapRegistry(cache).get(m.map_id, m.map_name)
        except Exception:
            mi = None
        try:
            names = {a["dev"]: a["name"] for a in AgentRegistry(cache).load() if a.get("dev")}
        except Exception:
            names = {}
        game = app.extensions["nexus"].get("game")              # 4.48: the map from the game's files
        try:
            gd = game.game(m.map_name) if game is not None and mi is not None else None
        except Exception:
            gd = None
        c = rv.Ctx(data, m, mi, names, gd)
        with _lock:
            ctxs[mid] = c
            while len(ctxs) > KEEP:
                ctxs.popitem(last=False)
        return c

    def me_in(c: rv.Ctx, p) -> str:
        rid = p.riot_id.lower()
        return next((q for q, pl in c.match.players.items() if f"{pl.name}#{pl.tag}".lower() == rid), "")

    def allowed(pid: int, mid: str):
        p, can_edit = view_profile(pid)                  # 404 for someone who may not open this player
        c = ctx(mid, p.region)
        if c is None:
            abort(404)
        return p, can_edit, c

    @app.get("/profiles/<int:pid>/replay/<match_id>")
    def replay_view(pid: int, match_id: str):
        p, can_edit, c = allowed(pid, match_id)
        me = me_in(c, p)
        rounds = c.rounds(me)
        start = request.args.get("round", type=int)
        if start is None or not any(r["i"] == start and r["has"] for r in rounds):
            start = next((r["i"] for r in rounds if r["has"]), 0)
        start_t = request.args.get("t", type=float) or 0.0                # 5.52: a moment of the round (s)
        boot = {"mid": c.match.match_id.lower(), "pid": pid, "map": c.match.map_name, "api": "/api/maps3d/",
                "round_api": f"/api/replay/{c.match.match_id.lower()}/round/", "comments_api":
                f"/api/replay/{c.match.match_id.lower()}/comments?pid={pid}", "rounds": rounds,
                "players": c.players(me), "start": start, "start_t": max(0.0, min(start_t, 200.0)), "replay": True, "user": g.user.username,
                "sens": 0.4, "util_col": UTIL_COL,
                "agents": app.extensions["nexus"].get("agents_boot", dict)(), "game_map": c.game is not None,
                **app.extensions["nexus"].get("motion_boot", lambda: {"anims": None, "guns": {}})()}
        util = c.utility_check()
        deaths = c.death_summary(me) if me else None
        ours = {x["i"] for x in boot["players"] if x["ours"]}
        util["players"].sort(key=lambda u: (u["i"] not in ours, u["i"]))      # your team first
        return render_template("replay_view.html", p=p, active_pid=pid, can_edit=can_edit, m=c.match, boot=boot,
                               rounds=rounds, players=boot["players"], util=util,
                               quality=c.quality, has_map=c.mi is not None, deaths=deaths,
                               coach_url=url_for("coach", pid=pid, match_id=c.match.match_id) if can_edit else "")

    @app.get("/api/replay/<match_id>/round/<int:idx>")
    def replay_round(match_id: str, idx: int):
        pid = request.args.get("pid", type=int)
        if not pid:
            abort(400)
        _p, _e, c = allowed(pid, match_id)
        d = c.round_view(idx)
        if d is None:
            return jsonify(error="This round isn't in the replay."), 404
        return jsonify(d)

    @app.get("/api/replay/<match_id>/comments")
    def replay_comments(match_id: str):
        pid = request.args.get("pid", type=int) or abort(400)
        allowed(pid, match_id)
        return jsonify(comments=_public(read_comments(store, match_id.lower())))

    @app.post("/api/replay/<match_id>/comments")
    def replay_comment_add(match_id: str):
        pid = request.args.get("pid", type=int) or abort(400)
        _p, _e, c = allowed(pid, match_id)
        b = request.get_json(silent=True) or {}
        text = " ".join(str(b.get("text") or "").split())[:MAX_COMMENT]
        try:
            rnd, t = int(b.get("round")), round(float(b.get("t") or 0), 1)
        except (TypeError, ValueError):
            return jsonify(error="Round and time are missing."), 400
        if not text:
            return jsonify(error="The comment is empty."), 400
        if not 0 <= rnd < len(c.match.rounds):
            return jsonify(error="That round isn't in the match."), 400
        item = {"id": uuid.uuid4().hex[:12], "round": rnd, "t": max(0.0, t), "text": text,
                "uid": g.user.id, "user": g.user.username, "at": int(time.time())}
        with _lock:
            items = read_comments(store, match_id.lower())
            items.append(item)
            _write_comments(store, match_id.lower(), items)
        return jsonify(ok=True, comment=_public([item])[0])

    @app.delete("/api/replay/<match_id>/comments/<cid>")
    def replay_comment_delete(match_id: str, cid: str):
        pid = request.args.get("pid", type=int) or abort(400)
        allowed(pid, match_id)
        with _lock:
            items = read_comments(store, match_id.lower())
            it = next((x for x in items if x.get("id") == cid), None)
            if it is None:
                return jsonify(error="That comment doesn't exist."), 404
            if it.get("uid") != g.user.id and not getattr(g.user, "is_admin", False):
                return jsonify(error="Only the person who wrote it can delete it."), 403
            _write_comments(store, match_id.lower(), [x for x in items if x.get("id") != cid])
        return jsonify(ok=True)

    # ------------------------------------------------------------------ 5.60: watch together
    # One person hosts, everyone with the link follows: the round, the time, play / pause, the speed and the camera.
    # Kept in memory (rooms last WATCH_KEEP_S after the last change); anyone in the room may take over when the host
    # has been silent for WATCH_IDLE_S. Joining needs the link's code and being allowed to open the match.
    rooms: dict[str, dict] = {}

    def room_of(mid: str, code: str) -> dict | None:
        now = time.time()
        with _lock:
            for k in [k for k, r in rooms.items() if now - r["at"] > WATCH_KEEP_S]:
                rooms.pop(k)
            r = rooms.get(f"{mid.lower()}:{code}")
        return r

    def clean_state(b: dict, c: rv.Ctx) -> dict | None:
        try:
            rnd, t = int(b.get("round")), max(0.0, min(300.0, float(b.get("t") or 0)))
            speed = float(b.get("speed") or 1)
        except (TypeError, ValueError):
            return None
        if not 0 <= rnd < len(c.match.rounds) or speed not in (0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0):
            return None
        cam = b.get("cam") if isinstance(b.get("cam"), dict) else {}
        out_cam = {}
        for k in ("x", "y", "z", "yaw", "pitch"):
            v = cam.get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e5:
                out_cam[k] = round(float(v), 3)
        follow = b.get("follow")
        return {"round": rnd, "t": round(t, 2), "playing": bool(b.get("playing")), "speed": speed,
                "mode": "player" if b.get("mode") == "player" else "free",
                "follow": follow if isinstance(follow, int) and 0 <= follow < 20 else None, "cam": out_cam}

    def room_view(r: dict, now: float) -> dict:
        viewers = [v for v in r["viewers"].values() if now - v["at"] < WATCH_IDLE_S]
        return {"code": r["code"], "host": r["host"], "host_id": r["host_id"], "state": r["state"], "seq": r["seq"],
                "viewers": len(viewers), "names": sorted(v["name"] for v in viewers),
                "host_idle": now - r["host_at"] > WATCH_IDLE_S, "you_host": r["host_id"] == g.user.id}

    @app.post("/api/replay/<match_id>/watch")
    def replay_watch_start(match_id: str):
        """Start watching together: you host. -> {code, url}"""
        pid = request.args.get("pid", type=int) or abort(400)
        _p, _e, c = allowed(pid, match_id)
        st = clean_state(request.get_json(silent=True) or {}, c) or {"round": 0, "t": 0.0, "playing": False, "speed": 1.0,
                                                                     "mode": "free", "follow": None, "cam": {}}
        code = uuid.uuid4().hex[:8]
        now = time.time()
        with _lock:
            rooms[f"{match_id.lower()}:{code}"] = {"code": code, "host": g.user.label, "host_id": g.user.id, "state": st,
                                                   "seq": 1, "at": now, "host_at": now, "viewers": {}}
        return jsonify(code=code, url=url_for("replay_view", pid=pid, match_id=match_id.lower(), watch=code))

    @app.route("/api/replay/<match_id>/watch/<code>", methods=["GET", "POST"])
    def replay_watch(match_id: str, code: str):
        """GET: where the host is (and you're counted as watching). POST (the host): the new state; with
        {"take": true} anyone takes over once the host has been silent for a while."""
        pid = request.args.get("pid", type=int) or abort(400)
        _p, _e, c = allowed(pid, match_id)
        if not code.isalnum() or len(code) != 8:
            abort(404)
        r = room_of(match_id, code)
        if r is None:
            return jsonify(error="This watch link has ended."), 404
        now = time.time()
        with _lock:
            if request.method == "GET":
                if g.user.id != r["host_id"]:
                    r["viewers"][g.user.id] = {"name": g.user.label, "at": now}
                return jsonify(room_view(r, now))
            b = request.get_json(silent=True) or {}
            if b.get("take"):
                if r["host_id"] != g.user.id and not now - r["host_at"] > WATCH_IDLE_S:
                    return jsonify(error="The host is still here."), 409
                r["viewers"].pop(g.user.id, None)
                r["host"], r["host_id"], r["host_at"] = g.user.label, g.user.id, now
            elif r["host_id"] != g.user.id:
                return jsonify(error="Only the host moves everyone."), 403
            st = clean_state(b.get("state") or {}, c) if b.get("state") is not None else None
            if b.get("state") is not None and st is None:
                return jsonify(error="That's no replay position."), 400
            if st is not None and st != r["state"]:
                r["state"] = st
                r["seq"] += 1
            r["host_at"] = r["at"] = now
            return jsonify(room_view(r, now))

    # ------------------------------------------------------------------ 5.62: clips shared with the team
    # A clip from the 3D replay (● Clip, a WebM made in the browser) kept on the server with the match: everyone who
    # can open the match sees it under the replay, and it can go to the team's #clips channel on Discord.
    def clip_dir(mid: str) -> Path:
        if not valid_match_id(mid):
            abort(404)
        return safe_join(Path(store.data_dir) / "clips3d", mid.lower())

    def clip_index(mid: str) -> list[dict]:
        try:
            return json.loads((clip_dir(mid) / "index.json").read_text())
        except (OSError, ValueError):
            return []

    def clip_public(mid: str, pid: int, items: list[dict]) -> list[dict]:
        return [{k: x[k] for k in ("id", "round", "t", "note", "by", "at", "mb")} |
                {"url": url_for("replay_clip_file", match_id=mid.lower(), cid=x["id"], pid=pid), "mine": x.get("uid") == g.user.id}
                for x in sorted(items, key=lambda x: -x["at"])]

    @app.route("/api/replay/<match_id>/clips", methods=["GET", "POST"])
    def replay_clips(match_id: str):
        pid = request.args.get("pid", type=int) or abort(400)
        p, _e, c = allowed(pid, match_id)
        mid = c.match.match_id.lower()
        if request.method == "GET":
            return jsonify(clips=clip_public(mid, pid, clip_index(mid)))
        data = request.get_data(cache=False)
        if not data or len(data) > CLIP_MAX_BYTES:
            return jsonify(error=f"A clip can be up to {CLIP_MAX_BYTES // 1024 ** 2} MB."), 400
        if data[:4] != b"\x1a\x45\xdf\xa3" and data[4:8] != b"ftyp":
            return jsonify(error="That's no video (WebM or MP4)."), 400
        try:
            rnd = max(0, min(len(c.match.rounds) - 1, int(request.args.get("round", 0))))
            t = round(max(0.0, min(300.0, float(request.args.get("t", 0)))), 1)
        except ValueError:
            return jsonify(error="Round and time are missing."), 400
        ext = "mp4" if data[4:8] == b"ftyp" else "webm"
        cid = uuid.uuid4().hex[:12]
        d = clip_dir(mid)
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{cid}.{ext}").write_bytes(data)
        item = {"id": cid, "ext": ext, "round": rnd, "t": t, "note": " ".join(request.args.get("note", "").split())[:200],
                "uid": g.user.id, "by": g.user.label, "at": int(time.time()), "mb": round(len(data) / 1024 ** 2, 1)}
        with _lock:
            items = clip_index(mid)
            items.append(item)
            atomic.write_json(d / "index.json", items[-CLIP_KEEP:])
            for old in items[:-CLIP_KEEP]:
                (d / f"{old['id']}.{old.get('ext', 'webm')}").unlink(missing_ok=True)
        posted = ""
        if request.args.get("discord") == "1":
            from ..discord import DiscordError, channel, post_file
            team = next((t for t in store.teams_for_user(g.user.id)
                         if any(m.get("pid") == pid for m in t.member_list) and channel(t.discord_info, "clip")), None)
            if team is None:
                posted = "No team of this player has a Discord channel for clips."
            else:
                text = f"🎬 **{c.match.map_name}**, round {rnd + 1} · {g.user.label}" + (f": {item['note']}" if item["note"] else "")
                try:
                    post_file(channel(team.discord_info, "clip"), text, f"nexus-r{rnd + 1}.{ext}", data,
                              content_type=f"video/{ext}")
                    posted = "ok"
                except (DiscordError, OSError):
                    app.logger.exception("clip to Discord")
                    posted = "Discord didn't take the clip (the server log has why)."
        return jsonify(ok=True, clip=clip_public(mid, pid, [item])[0], discord=posted)

    def team_clips_of(t, since: float) -> list[dict]:
        """5.74: the clips shared on the team's players' matches since `since`: [{mid, pid, map?, …clip}]."""
        sr = app.extensions["nexus"]["stats"]
        out = []
        for m in t.member_list:
            try:
                rows = sr.games(m["pid"]).rows()
            except Exception:                                  # noqa: BLE001
                continue
            for r in rows[-60:]:
                mid = str(r.get("match_id") or "").lower()
                if not valid_match_id(mid) or any(x["mid"] == mid for x in out):
                    continue
                for x in clip_index(mid):
                    if x.get("at", 0) >= since:
                        out.append({**{k: x[k] for k in ("id", "round", "note", "by", "at", "mb")}, "mid": mid, "pid": m["pid"],
                                    "map": r.get("map", ""), "ext": x.get("ext", "webm")})
        return sorted(out, key=lambda x: -x["at"])
    app.extensions["nexus"]["team_clips_of"] = team_clips_of
    app.extensions["nexus"]["clip_path"] = lambda mid, cid, ext: safe_join(clip_dir(mid), f"{cid}.{ext}")

    @app.get("/api/replay/<match_id>/clips/<cid>")
    def replay_clip_file(match_id: str, cid: str):
        pid = request.args.get("pid", type=int) or abort(400)
        allowed(pid, match_id)
        it = next((x for x in clip_index(match_id) if x["id"] == cid), None)
        if it is None:
            abort(404)
        from flask import send_file
        return send_file(safe_join(clip_dir(match_id), f"{it['id']}.{it.get('ext', 'webm')}"), mimetype=f"video/{it.get('ext', 'webm')}",
                         conditional=True)

    @app.delete("/api/replay/<match_id>/clips/<cid>")
    def replay_clip_delete(match_id: str, cid: str):
        pid = request.args.get("pid", type=int) or abort(400)
        allowed(pid, match_id)
        with _lock:
            items = clip_index(match_id)
            it = next((x for x in items if x["id"] == cid), None)
            if it is None:
                return jsonify(error="That clip doesn't exist."), 404
            if it.get("uid") != g.user.id and not getattr(g.user, "is_admin", False):
                return jsonify(error="Only the person who shared it can delete it."), 403
            (clip_dir(match_id) / f"{it['id']}.{it.get('ext', 'webm')}").unlink(missing_ok=True)
            atomic.write_json(clip_dir(match_id) / "index.json", [x for x in items if x["id"] != cid])
        return jsonify(ok=True)

    app.extensions["nexus"]["replay_rooms"] = rooms
    app.extensions["nexus"]["replay_ctx"] = ctx              # for tests
    app.extensions["nexus"]["replay_me"] = me_in             # 5.58: clutch drills


def _public(items: list[dict]) -> list[dict]:
    return [{k: v for k, v in it.items() if k != "uid"} | {"mine": it.get("uid") == g.user.id}
            for it in sorted(items, key=lambda x: (x.get("round", 0), x.get("t", 0), x.get("at", 0)))]


UTIL_COL = {"smoke": "#aab3c2", "wall": "#7dd3fc", "slow": "#7fc4ff", "damage": "#ff8a3d", "trap": "#f2b84b",
            "recon": "#c58cff", "orb": "#c58cff", "flash": "#ffffff"}
