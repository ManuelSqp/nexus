"""5.00: the Nexus app's status from each PC (stats/apphealth.py), the recording checklist, the app line per player
on the team page, and storage: what takes space on the server and cleaning up old videos and clips.

The app sends its status to /api/companion/status every time it checks; it's kept in
data/companion/<user>/status.json ({device id: status}), the newest of a user's PCs counts.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from flask import flash, g, jsonify, redirect, render_template, request, url_for

from ..stats import apphealth as ah
from .overview import human

MAX_DEVICES = 6
_lock = threading.Lock()

# what can be cleaned up: kind -> (label, what goes, which files)
KINDS = {
    "vods": ("Uploaded match videos", "the video of reports older than this (the reports stay, without video)"),
    "clips": ("Cut clips", "clips cut from reports (highlights, downloads); they're cut again when someone asks"),
    "app_clips": ("Videos from the Nexus app", "matches the app uploaded that no report used yet"),
    "tmp": ("Unfinished uploads", "uploads that stopped half way"),
    "cache": ("Match cache", "match data loaded from HenrikDev longer ago than this; it's loaded again when needed (5.2)"),
}
DAY_CHOICES = (3, 7, 14, 30, 60, 90)


def status_path(store, uid: int) -> Path:
    return store.data_dir / "companion" / str(int(uid)) / "status.json"


def read_statuses(store, uid: int) -> dict:
    try:
        d = json.loads(status_path(store, uid).read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_status(store, uid: int, device_id: int, device: str, b: dict, now: float | None = None) -> dict:
    st = dict(ah.clean(b), at=now or time.time(), device=str(device or "PC")[:60])
    p = status_path(store, uid)
    with _lock:
        d = read_statuses(store, uid)
        d[str(int(device_id))] = st
        if len(d) > MAX_DEVICES:                    # forget the PCs that reported longest ago
            for k, _ in sorted(d.items(), key=lambda kv: float(kv[1].get("at") or 0))[:len(d) - MAX_DEVICES]:
                d.pop(k, None)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1))
        tmp.replace(p)
    return st


# ---------------------------------------------------------------------- storage
def _files(folder: Path, pattern: str = "**/*"):
    if not folder.is_dir():
        return
    for f in folder.glob(pattern):
        if f.is_file():
            yield f


def candidates(data_dir: Path, kind: str, days: int, now: float | None = None) -> list[Path]:
    """The files of one kind older than `days` days (unfinished uploads: older than a day, whatever `days` says)."""
    now = now or time.time()
    cut = now - (1 if kind == "tmp" else max(1, int(days))) * 86400
    data_dir = Path(data_dir)
    if kind == "vods":
        files = _files(data_dir / "uploads")
    elif kind == "clips":
        files = _files(data_dir / "reports", "*/clips/*.mp4")
    elif kind == "app_clips":
        files = _files(data_dir / "companion", "*/*.mp4")
    elif kind == "tmp":
        files = _files(data_dir / "tmp")
    elif kind == "cache":
        files = _files(data_dir / "cache")
    else:
        return []
    out = []
    for f in files:
        try:
            if f.stat().st_mtime < cut:
                out.append(f)
        except OSError:
            pass
    return out


def preview(data_dir: Path, days: int, now: float | None = None) -> list[dict]:
    rows = []
    for kind, (label, what) in KINDS.items():
        fs = candidates(data_dir, kind, days, now)
        size = 0
        for f in fs:
            try:
                size += f.stat().st_size
            except OSError:
                pass
        rows.append({"kind": kind, "label": label, "what": what, "files": len(fs), "bytes": size, "size": human(size)})
    return rows


def clean(data_dir: Path, kinds: list[str], days: int, now: float | None = None) -> tuple[int, int]:
    """Delete them. -> (files, bytes)."""
    n = freed = 0
    for kind in kinds:
        if kind not in KINDS:
            continue
        for f in candidates(data_dir, kind, days, now):
            try:
                size = f.stat().st_size
                f.unlink()
                n += 1
                freed += size
            except OSError:
                pass
    return n, freed


def auto_tick(store, now: float | None = None) -> int:
    """Once a day: videos and cut clips older than storage_auto_days (0 = never). -> files deleted."""
    now = now or time.time()
    try:
        days = int(store.get("storage_auto_days") or 0)
        last = float(store.get("storage_auto_last") or 0)
    except ValueError:
        return 0
    if days <= 0 or now - last < 86400:
        return 0
    store.set("storage_auto_last", str(int(now)))
    n, freed = clean(store.data_dir, ["vods", "clips", "tmp"], days, now)
    if n:
        import logging
        logging.getLogger(__name__).info("storage: %s old files deleted (%s)", n, human(freed))
    return n


def register(app, store, admin_required) -> None:
    from .. import __version__
    ext = app.extensions["nexus"]

    @app.post("/api/companion/status")
    def companion_status():
        """The app's status (5.00): versions, folders found, last recording and upload. Kept per PC."""
        b = request.get_json(silent=True)
        if not isinstance(b, dict):
            return jsonify(error="expected a JSON object"), 400
        dev = next((d for d in store.devices(g.user.id) if d["id"] == g.device_id), None)
        save_status(store, g.user.id, g.device_id, dev["name"] if dev else "PC", b)
        return jsonify(ok=True)

    def newest_of(uid: int) -> dict | None:
        return ah.newest(read_statuses(store, uid))

    def app_lines(t) -> list[dict]:
        """The team page's "Nexus app" card: one line per member, from the newest PC of the member's own Nexus
        account (linked by the in-game name in Account; the players' profiles all belong to the team's owner)."""
        out = []
        for m in t.member_list:
            p = store.profile(m["pid"])
            if p is None:
                continue
            uid = m.get("user_id")
            line = ah.team_line(newest_of(uid), __version__) if uid else {"state": "off", "text": "No Nexus account linked"}
            out.append(dict(line, name=p.name, pid=p.id, kind=m.get("kind", "")))
        return out
    ext["app_lines"] = app_lines

    @app.get("/recording-check")
    def recording_check():
        """Is everything set for the next match to be recorded and uploaded? One checklist per PC."""
        now = time.time()
        pcs = []
        for dev_id, st in sorted(read_statuses(store, g.user.id).items(), key=lambda kv: -float(kv[1].get("at") or 0)):
            items = ah.checklist(st, __version__, now)
            pcs.append({"device": st.get("device") or "PC", "items": items, "state": ah.summary(items)})
        if not pcs:
            items = ah.checklist(None, __version__, now)
            pcs.append({"device": "", "items": items, "state": ah.summary(items)})
        return render_template("recording_check.html", pcs=pcs, version=__version__)

    # ------------------------------------------------------------------ storage (admins)
    @app.route("/admin/storage", methods=["GET", "POST"])
    @admin_required
    def admin_storage():
        from .overview import disk
        try:
            days = int(request.values.get("days") or 30)
        except ValueError:
            days = 30
        days = days if days in DAY_CHOICES else 30
        if request.method == "POST":
            what = request.form.get("do")
            if what == "clean":
                kinds = [k for k in request.form.getlist("kind") if k in KINDS]
                n, freed = clean(store.data_dir, kinds, days)
                flash(f"{n} file{'s' if n != 1 else ''} deleted, {human(freed)} free again." if n else "Nothing to delete.")
                ext_cache = __import__("nexus.web.overview", fromlist=["_cache"])._cache
                ext_cache.pop(f"disk:{store.data_dir}", None)          # measure again
            elif what == "auto":
                auto = request.form.get("storage_auto_days", "0")
                store.set("storage_auto_days", auto if auto in {"0", *map(str, DAY_CHOICES)} else "0")
                keep = request.form.get("companion_keep_days", "14")
                store.set("companion_keep_days", keep if keep in {str(d) for d in DAY_CHOICES} else "14")
                store.set("auto_clips", "1" if request.form.get("auto_clips") else "0")
                store.set("shrink_app_vods", "1" if request.form.get("shrink_app_vods") else "0")      # 5.110
                flash("Saved.")
            return redirect(url_for("admin_storage", days=days))
        return render_template("admin_storage.html", disk=disk(store.data_dir), rows=preview(store.data_dir, days),
                               days=days, choices=DAY_CHOICES, auto_days=store.get("storage_auto_days") or "0",
                               keep_days=store.get("companion_keep_days") or "14", auto_clips=store.get("auto_clips") != "0",
                               shrink=store.get("shrink_app_vods") != "0")

    ext.setdefault("ticks", []).append(lambda: auto_tick(store))
    from . import vodshrink
    ext["ticks"].append(lambda: vodshrink.tick(store))                  # 5.110: older reports, one at a time

    def winprob_tick():                                               # 5.114: learn win chances once a day

        from .. import pipeline
        from ..stats import winprob
        t = winprob.table(store.data_dir / "cache")
        if t is None or time.time() - t.get("at", 0) >= winprob.REBUILD_S:
            def run():
                from ..stats import buydecide                         # 5.126: buys at every rank, the same matches
                winprob.refresh(store.data_dir / "cache", pipeline.load_match_from_file)
                buydecide.refresh(store.data_dir / "cache", pipeline.load_match_from_file)
            threading.Thread(target=run, daemon=True, name="winprob").start()
    ext["ticks"].append(winprob_tick)

    def heatmaps_tick():                                              # 5.118: winners' positions, once a day
        from .. import pipeline
        from ..maps import MapRegistry
        from ..stats import heatmaps as hm
        from .replays import replays_dir
        cache = store.data_dir / "cache"
        t = hm.load(cache)
        if t is not None and time.time() - t.get("at", 0) < hm.REBUILD_S:
            return
        reg = MapRegistry(cache)

        def uv_for(map_id, name):
            try:
                info = reg.get(map_id, name)
            except Exception:                                         # noqa: BLE001
                info = None
            return info.to_uv if info else None
        def mi_for(map_id, name):
            try:
                return reg.get(map_id, name)
            except Exception:                                         # noqa: BLE001
                return None

        def run():
            from ..stats import ghost
            from ..stats import roles as agent_roles
            hm.refresh(replays_dir(store), cache, pipeline.load_match_from_file, uv_for)
            agent_roles.load(cache)                                   # 5.125: the ghost run's index of every round
            ghost.refresh(replays_dir(store), cache, pipeline.load_match_from_file, mi_for, agent_roles.role_of)
            ghost.all_rounds(cache)                                   # 5.128: in memory before anyone opens the page
        threading.Thread(target=run, daemon=True, name="heatmaps").start()
    ext["ticks"].append(heatmaps_tick)
