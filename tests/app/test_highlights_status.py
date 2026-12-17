"""5.00: highlights cut from reports, the app's status and the recording check, the app on the team page, storage
clean-up on the server and of Medal's recordings in the app."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "desktop"))
from helpers import ADMIN_PW, MATCH_ID, add_profile, setup_admin  # noqa: E402,F401

from nexus.stats import apphealth as ah  # noqa: E402
from nexus.stats import highlights as hl  # noqa: E402
from nexus.web import apphealth as wah  # noqa: E402

FFMPEG = shutil.which("ffmpeg")


def rnd(n, kills, times, **pf):
    return {"number": n, "player_facts": dict({"kills": kills, "won": True, "clutch": None, "first_kill": False}, **pf),
            "vod": {"start": 0, "kills": times, "your_kills": times} if times else {"start": 0, "kills": []}}


def test_highlights_pick():
    report = {"rounds": [rnd(1, 1, [100.0]), rnd(2, 5, [200, 205, 210, 215, 260]), rnd(3, 3, [300, 304, 309]),
                         rnd(4, 2, [400, 408], clutch="1v2 won"), rnd(5, 2, [500, 503], first_kill=True),
                         rnd(6, 4, [], won=False)]}
    h = hl.pick(report)
    assert [x["round"] for x in h] == [2, 4, 3, 5] and h[0]["kind"] == "ace" and h[1]["label"] == "Clutch 1v2 (2k)"
    ace = h[0]                                          # 60 s of kills: the last 30 s, ending after the last kill
    assert ace["len"] == 30 and ace["t"] == round(260 + hl.TAIL_S - 30, 1)
    three = next(x for x in h if x["round"] == 3)
    assert three["t"] == 296.0 and three["len"] == 16 and hl.file_name(three) == "296.0_16.mp4"
    assert hl.clip_window([10.0]) == (6.0, hl.MIN_LEN) and hl.clip_window([]) is None
    assert hl.pick({"rounds": [rnd(1, 4, [])]}) == [] and len(hl.pick(report, limit=2)) == 2


def test_checklist():
    now = 2_000_000_000.0
    assert ah.checklist(None, "5.0.0", now)[0]["state"] == "bad"
    good = ah.clean({"version": "5.0.0", "upload_matches": True, "medal_ok": True, "ffmpeg_ok": True, "demos_ok": True,
                     "send_replays": True, "last_recording": {"name": "x", "at": now - 3600},
                     "last_upload": {"name": "Ascent 13-9", "at": now - 7200}, "junk": "x" * 999})
    assert "junk" not in good
    good["at"] = now - 60
    items = ah.checklist(good, "5.0.0", now)
    assert ah.summary(items) == "ok" and any("Ascent 13-9" in i["title"] for i in items)
    old = dict(good, version="4.99.0", at=now - 2 * 3600, skipped=2, last_skip="the start time and length don't fit",
               medal_gb=350.0, last_upload=None)
    items = {i["key"]: i for i in ah.checklist(old, "5.0.0", now)}
    assert items["app"]["state"] == "warn" and items["version"]["state"] == "warn" and items["skipped"]["state"] == "warn"
    assert items["disk"]["state"] == "warn" and items["uploaded"]["state"] == "warn"
    off = ah.checklist(dict(good, upload_matches=False), "5.0.0", now)
    assert off[-1]["key"] == "upload" and off[-1]["state"] == "bad"
    line = ah.team_line(old, "5.0.0", now)
    assert line["state"] == "warn" and line["text"].startswith("last seen 2 h ago · 4.99.0 · ")
    assert ah.team_line(good, "5.0.0", now) == {"state": "ok", "text": "running · 5.0.0 · recording ok"}
    assert ah.team_line(None, "5.0.0")["state"] == "off"
    assert ah.version_tuple("4.99.0") < ah.version_tuple("5.0.0") and ah.version_tuple("") == (0,)
    assert ah.clean({"medal_gb": "lots", "waiting": -4})["medal_gb"] == 0.0


def test_storage_candidates(tmp_path):
    now = time.time()
    old, new = now - 40 * 86400, now - 86400

    def put(rel, mtime):
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x" * 100)
        os.utime(f, (mtime, mtime))
        return f
    put("uploads/1/a.mp4", old), put("uploads/1/b.mp4", new)
    put("reports/j1/clips/1.0_15.mp4", old), put("reports/j1/report.json", old)
    put("companion/1/m.mp4", old), put("companion/1/index.json", old), put("tmp/u.part", now - 2 * 86400)
    rows = {r["kind"]: r for r in wah.preview(tmp_path, 30, now)}
    assert rows["vods"]["files"] == 1 and rows["clips"]["files"] == 1 and rows["app_clips"]["files"] == 1
    assert rows["tmp"]["files"] == 1 and rows["vods"]["size"] == "100 B"
    n, freed = wah.clean(tmp_path, ["vods", "clips", "nope"], 30, now)
    assert (n, freed) == (2, 200) and (tmp_path / "uploads/1/b.mp4").exists() and (tmp_path / "reports/j1/report.json").exists()


def test_status_check_team_and_storage_pages(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    page = c.get("/recording-check").data.decode()
    assert "reported from any PC" in page and "Not ready" in page
    anon = app.test_client()
    token = anon.post("/api/companion/login", json={"username": "manuel", "password": ADMIN_PW, "device": "Gaming PC"}).get_json()["token"]
    H = {"Authorization": f"Bearer {token}"}
    import nexus
    st = {"version": nexus.__version__, "upload_matches": True, "medal_ok": True, "ffmpeg_ok": True,
          "last_recording": {"name": "MedalTVValorant20261201200000000.mp4", "at": time.time() - 600},
          "last_upload": {"name": "Ascent 13-9", "at": time.time() - 300}}
    assert anon.post("/api/companion/status", headers=H, json=st).get_json() == {"ok": True}
    assert anon.post("/api/companion/status", headers=H, data="x").status_code == 400
    assert app.test_client().post("/api/companion/status", json=st).status_code == 401
    uid = store.user_by_name("manuel").id
    saved = wah.read_statuses(store, uid)
    assert len(saved) == 1 and next(iter(saved.values()))["device"] == "Gaming PC"
    page = c.get("/recording-check").data.decode()
    assert "Gaming PC" in page and "Ready" in page and "Ascent 13-9" in page
    tid = store.create_team(uid, "Squad")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter"}])
    assert 'id="apps"' not in c.get(f"/teams/{tid}").data.decode()                  # 5.127: moved to Members & maps
    page = c.get(f"/teams/{tid}/settings").data.decode()
    assert 'id="apps"' in page and "No Nexus account linked" in page                  # whose app: the member's account
    store.update_team(tid, members=[{"pid": pid, "kind": "starter", "user_id": uid}])
    page = c.get(f"/teams/{tid}/settings").data.decode()
    assert "recording ok" in page
    page = c.get("/this-pc").data.decode()
    assert "/recording-check" in page and 'id="pc-keep-days"' in page
    # storage
    (store.data_dir / "uploads").mkdir(exist_ok=True)
    f = store.data_dir / "uploads" / "old.mp4"
    f.write_bytes(b"x" * 10)
    os.utime(f, (time.time() - 100 * 86400,) * 2)
    page = c.get("/admin/storage?days=30").data.decode()
    assert "Uploaded match videos" in page and "Clean up" in page
    r = c.post("/admin/storage", data={"do": "clean", "days": "30", "kind": ["vods"]})
    assert r.status_code == 302 and not f.exists()
    c.post("/admin/storage", data={"do": "auto", "days": "30", "storage_auto_days": "60", "companion_keep_days": "7"})
    assert store.get("storage_auto_days") == "60" and store.get("auto_clips") == "0" and store.get("companion_keep_days") == "7"
    assert wah.auto_tick(store) == 0 and wah.auto_tick(store) == 0            # once a day
    assert "Clean up old videos" in c.get("/admin/overview").data.decode()
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 0, 0)


def test_highlights_route(app, tmp_path):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    d = store.data_dir / "reports" / "hl1"
    d.mkdir(parents=True)
    (d / "report.json").write_text(json.dumps({"rounds": [rnd(3, 3, [30, 34, 39])]}))
    vod = d / "vod.mp4"
    vod.write_bytes(b"")
    store.create_job("hl1", pid, MATCH_ID, "both", vod_path=str(vod))
    store.update_job("hl1", status="done", json_path=str(d / "report.json"))
    r = c.get("/api/jobs/hl1/highlights").get_json()
    assert len(r["items"]) == 1 and r["items"][0]["url"] == "/jobs/hl1/clip?t=26.0&len=16" and not r["items"][0]["ready"]
    (d / "clips").mkdir()
    (d / "clips" / "26.0_16.mp4").write_bytes(b"x")
    assert c.get("/api/jobs/hl1/highlights").get_json()["items"][0]["ready"]


def test_cut_highlights(tmp_path):
    if not FFMPEG:
        return
    from types import SimpleNamespace

    from nexus.web import report_tools as rt
    vod = tmp_path / "vod.mp4"
    subprocess.run([FFMPEG, "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10", "-t", "60",
                    "-c:v", "libx264", "-y", str(vod)], check=True)
    jp = tmp_path / "report.json"
    jp.write_text(json.dumps({"rounds": [rnd(2, 3, [20, 22, 25])]}))
    store = SimpleNamespace(resolve=lambda p: Path(p) if p and Path(p).exists() else None)
    j = SimpleNamespace(id="x", vod_path=str(vod), json_path=str(jp))
    assert rt.cut_highlights(store, j) == 1 and (tmp_path / "clips" / "16.0_12.mp4").stat().st_size > 0
    assert rt.highlight_items(store, j)[0]["ready"]


def test_app_cleanup_and_status(tmp_path):
    from nexus_desktop import medal, sync
    from nexus_desktop.config import Settings
    now = time.time()
    m = tmp_path / "Medal"
    (m / "Clips").mkdir(parents=True)
    done = m / "MedalTVValorant20261101200000000.mp4"
    waiting = m / "MedalTVValorant20261102200000000.mp4"
    clip = m / "Clips" / "MedalTVValorant20261101200000000-1774815019.mp4"
    for f in (done, waiting, clip):
        f.write_bytes(b"x" * 1000)
        os.utime(f, (now - 20 * 86400,) * 2)
    s = Settings(player_id=1, medal_dir=str(m), recordings={done.name: {"state": "done", "matches": ["a"]},
                                                            waiting.name: {"state": "skipped", "why": "Medal paused"}})
    log = []
    assert sync.cleanup_recordings(s, log.append, now) == 0                     # switched off
    s.medal_keep_days = 30
    assert sync.cleanup_recordings(s, log.append, now) == 0                     # not old enough
    s.medal_keep_days = 7
    assert sync.cleanup_recordings(s, log.append, now) == 1 and not done.exists() and waiting.exists() and clip.exists()
    assert "its matches are on Nexus" in log[-1]
    rep = sync.status_report(s, FFMPEG or "", "5.0.0")
    assert rep["medal_ok"] and rep["medal_files"] == 1 and rep["skipped"] == 1 and rep["last_skip"] == "Medal paused"
    assert rep["last_recording"]["name"] == waiting.name and rep["last_recording"]["at"] == medal.start_of(waiting.name)
    assert ah.clean(rep)["last_recording"]["name"] == waiting.name and str(m) not in json.dumps(rep)
    sent = []

    class Api:
        def send_status(self, st):
            sent.append(st)
            from nexus_desktop.api import ApiError
            raise ApiError("Not found", 404)
    sync.send_status(s, Api(), "", "5.0.0")                                     # an older Nexus: no error
    assert sent and 7 in sync.KEEP_CHOICES
