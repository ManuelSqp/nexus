"""5.110: the Nexus app's full match recording is replaced by a small copy once its report is done."""
import json
import shutil

import pytest
from helpers import add_profile, setup_admin

from nexus.web import companion, vodshrink
from nexus.web.report_tools import ffmpeg

MID = "11111111-2222-3333-4444-555555555555"


def _setup(app):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    uid = store.profile(pid).owner_id
    d = companion.clips_dir(store, uid)
    d.mkdir(parents=True)
    rec = d / f"{MID}.mp4"
    rec.write_bytes(b"full recording" * 1000)
    companion._write_index(store, uid, {MID: {"file": rec.name, "pid": pid, "size": rec.stat().st_size, "at": 0}})
    rep = store.data_dir / "reports" / "j1"
    rep.mkdir(parents=True)
    (rep / "report.json").write_text("{}")
    store.create_job("j1", pid, MID, "both", vod_path=str(rec), vod_name="Medal.mp4", options={"uploaded": True})
    store.update_job("j1", status="done", json_path=str(rep / "report.json"))
    return c, store, uid, rec, rep


def test_shrink_replaces_the_recording(app, monkeypatch):
    c, store, uid, rec, rep = _setup(app)
    assert vodshrink.next_job(store) == "j1"
    monkeypatch.setattr(vodshrink, "encode", lambda src, dest: dest.write_bytes(b"small") or dest)
    assert vodshrink.shrink(store, "j1")
    j = store.job("j1")
    assert j.vod_path == str(rep / "vod.mp4") and store.resolve(j.vod_path).read_bytes() == b"small"
    assert not rec.exists() and MID not in companion.read_index(store, uid)
    assert vodshrink.next_job(store) is None and not vodshrink.shrink(store, "j1")        # done once
    assert c.get("/jobs/j1/vod").data == b"small"                                         # the report plays it


def test_switched_off_or_failing_leaves_everything(app, monkeypatch):
    c, store, uid, rec, rep = _setup(app)
    store.set("shrink_app_vods", "0")
    assert not vodshrink.shrink(store, "j1") and rec.exists()
    store.set("shrink_app_vods", "1")

    def boom(src, dest):
        raise RuntimeError("ffmpeg failed")
    monkeypatch.setattr(vodshrink, "encode", boom)
    assert not vodshrink.shrink(store, "j1") and rec.exists() and store.job("j1").vod_path == str(rec)
    store.update_job("j1", vod_path=str(store.data_dir / "uploads" / "x.mp4"))             # not an app recording
    assert vodshrink.next_job(store) is None


def test_the_setting_on_admin_storage(app):
    c, store, *_ = _setup(app)
    assert 'name="shrink_app_vods"' in c.get("/admin/storage").data.decode()
    c.post("/admin/storage", data={"do": "auto", "storage_auto_days": "0", "companion_keep_days": "14"})
    assert store.get("shrink_app_vods") == "0"


@pytest.mark.skipif(not ffmpeg() or not shutil.which("ffprobe"), reason="needs ffmpeg")
def test_encode_makes_a_small_720p_copy(tmp_path):
    import subprocess
    src = tmp_path / "in.mp4"
    subprocess.run([ffmpeg(), "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=1920x1080:rate=60:duration=2",
                    "-f", "lavfi", "-i", "sine=duration=2", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "10",
                    "-c:a", "aac", "-shortest", str(src)], check=True)
    out = vodshrink.encode(src, tmp_path / "vod.mp4")
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                      "stream=height,r_frame_rate", "-of", "json", str(out)],
                                     capture_output=True, text=True).stdout)["streams"][0]
    assert info["height"] == 720 and info["r_frame_rate"] == "30/1" and out.stat().st_size < src.stat().st_size
