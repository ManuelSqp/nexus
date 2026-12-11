"""4.90: the matches the Nexus app found in VALORANT's log file on a player's PC (desktop/nexus_desktop/gamelog.py),
custom games (scrims) included: their IDs are kept per player, the matches loaded from HenrikDev a few at a time
(web/replays.fetch_match, like the replay files' Custom games), and a team's custom games are matched to its scrims
and training matches in Availability, each ready for a review evening.

data/cache/gamelog/<profile id>.json: {"matches": {match id: {"at": the log's time, "added": unix time}}}."""
from __future__ import annotations

import json
import re
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from flask import abort, g, jsonify, request

from ..safepath import safe_join
from .replays import FETCH_PER_TICK, MATCH_RETRY_S, _misses, fetch_match, match_file
from .. import atomic

UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
KEEP = 500
PER_POST = 100
_lock = threading.Lock()


def log_dir(store) -> Path:
    d = Path(store.data_dir) / "cache" / "gamelog"
    d.mkdir(parents=True, exist_ok=True)
    return d


def log_file(store, pid: int) -> Path:
    return safe_join(log_dir(store), f"{int(pid)}.json")


def read(store, pid: int) -> dict:
    try:
        d = json.loads(log_file(store, pid).read_text())
        return d if isinstance(d, dict) and isinstance(d.get("matches"), dict) else {"matches": {}}
    except (OSError, ValueError):
        return {"matches": {}}


def add(store, pid: int, items) -> int:
    """New match IDs for a player -> how many weren't known."""
    if not isinstance(items, list):
        return 0
    with _lock:
        d = read(store, pid)
        n = 0
        for x in items[:PER_POST]:
            if not isinstance(x, dict):
                continue
            mid = str(x.get("id") or "").lower()
            if not UUID_RE.match(mid) or mid in d["matches"]:
                continue
            at = str(x.get("at") or "")[:19]
            d["matches"][mid] = {"at": at if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", at) else "", "added": time.time()}
            n += 1
        if len(d["matches"]) > KEEP:
            keep = sorted(d["matches"].items(), key=lambda kv: kv[1].get("added", 0))[-KEEP:]
            d["matches"] = dict(keep)
        atomic.write_json(log_file(store, pid), d)
    return n


def summary(raw: dict, puuids: set[str]) -> dict | None:
    """A cached v4 match -> {mode, custom, map, started_at, day (local), side (the team with most of ours), ours (how
    many of ours on it), score (ours first), won}."""
    d = raw.get("data") if isinstance(raw, dict) and "data" in raw else raw
    if not isinstance(d, dict):
        return None
    meta = d.get("metadata") or {}
    q = meta.get("queue") or {}
    mode = str((q.get("name") or q.get("id") or "") if isinstance(q, dict) else q or meta.get("mode") or "")
    mp = meta.get("map") or {}
    by_team: dict[str, int] = {}
    for pl in d.get("players") or []:
        if isinstance(pl, dict) and pl.get("puuid") in puuids:
            by_team[str(pl.get("team_id"))] = by_team.get(str(pl.get("team_id")), 0) + 1
    side, ours = (max(by_team.items(), key=lambda kv: kv[1]) if by_team else ("", 0))
    score, won = "", None
    teams = [t for t in d.get("teams") or [] if isinstance(t, dict)]
    mine = next((t for t in teams if str(t.get("team_id")) == side), None)
    other = next((t for t in teams if t is not mine), None)
    if mine and other:
        a, b = (mine.get("rounds") or {}).get("won"), (other.get("rounds") or {}).get("won")
        if isinstance(a, int) and isinstance(b, int):
            score, won = f"{a}–{b}", (a > b if a != b else None)
    started = str(meta.get("started_at") or "")
    try:
        day = datetime.fromisoformat(started.replace("Z", "+00:00")).astimezone().date().isoformat()
    except ValueError:
        day = started[:10]
    return {"mode": mode, "custom": "custom" in mode.lower(), "map": (mp.get("name") if isinstance(mp, dict) else str(mp)) or "",
            "started_at": started, "day": day, "side": side, "ours": ours, "score": score, "won": won}


def team_customs(store, t, member_puuids, days: int = 30, extra_ids=()) -> list[dict]:
    """The team's custom games of the last days (at least 2 of the team on one side), newest first: from the
    members' logs and the replay files' matches (extra_ids). [{match_id, map, day, started_at, score, won, ours}]"""
    puuids = set(member_puuids)
    ids: set[str] = set(extra_ids)
    for m in t.member_list:
        ids |= set(read(store, m["pid"])["matches"])
    cut = (date.today() - timedelta(days=days)).isoformat()
    out = []
    for mid in ids:
        try:
            raw = json.loads(match_file(store, mid).read_text())
        except Exception:
            continue
        s = summary(raw, puuids)
        if s and s["custom"] and s["ours"] >= 2 and s["day"] >= cut:
            out.append({"match_id": mid, **{k: s[k] for k in ("map", "day", "started_at", "score", "won", "ours")}})
    out.sort(key=lambda x: x["started_at"], reverse=True)
    return out


def register(app, store) -> None:
    @app.post("/api/companion/players/<int:pid>/game-log")
    def companion_game_log(pid: int):
        p = store.profile(pid)
        if p is None or p.owner_id != g.user.id:
            abort(404)
        body = request.get_json(silent=True) or {}
        return jsonify(new=add(store, pid, body.get("matches")))

    def fetch() -> int:
        """Every 5 minutes: a few of the matches from players' logs that aren't loaded yet."""
        if not store.get("henrik_api_key"):
            return 0
        n = 0
        for f in sorted(log_dir(store).glob("*.json")):
            try:
                pid = int(f.stem)
            except ValueError:
                continue
            p = store.profile(pid)
            if p is None:
                continue
            miss = _misses(store)
            for mid, x in sorted(read(store, pid)["matches"].items(), key=lambda kv: -kv[1].get("added", 0)):
                if match_file(store, mid).is_file():
                    continue
                last = miss.get(mid)
                if last and time.time() - float(last.get("t") or 0) < MATCH_RETRY_S:
                    continue
                fetch_match(store, mid, p.region)
                n += 1
                if n >= FETCH_PER_TICK:
                    return n
        return n
    app.extensions["nexus"].setdefault("ticks", []).append(fetch)
    app.extensions["nexus"]["gamelog_fetch"] = fetch                 # for tests

    def customs(t, puuids, days: int = 30) -> list[dict]:
        from .. import replayfile
        from .replays import replays_dir
        try:
            kept = replayfile.stored(replays_dir(store))         # the replay files' matches (Customs among them)
        except Exception:
            kept = []
        return team_customs(store, t, puuids, days, kept)
    app.extensions["nexus"]["team_customs"] = customs
