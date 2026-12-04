"""5.15: comms review: consent required, transcription (faked here) lined up with the rounds, quiet rounds, the audio
deleted after transcribing, delete."""
import io

from helpers import MATCH_ID, setup_admin
from test_discord_bot import _setup

from nexus.pipeline import load_match_from_file
from nexus.stats import comms as cm
from nexus.web.comms import _offset


def test_align_and_summary(synthetic):
    m = load_match_from_file(synthetic["match"])
    rs = cm.rounds_of(m, m.teams[0])
    assert rs[0]["start_s"] == 0 and all(r["end_s"] > r["start_s"] for r in rs)
    segs = [{"start": 30 + rs[0]["start_s"] + 2, "end": 33, "text": "two A main, push"},
            {"start": 30 + rs[1]["start_s"] + 1, "end": 31, "text": "ok"}]
    al = cm.align(segs, rs, offset_s=30)
    assert al[0]["words"] == 4 and not al[0]["quiet"] and al[0]["lines"][0]["t"] == 2.0
    assert al[1]["quiet"] and al[-1]["lines"] == []
    if rs[0]["first_kill_s"] is not None and rs[0]["first_kill_s"] > 2:
        assert al[0]["called_first"] is True
    s = cm.summary(al)
    assert s["rounds"] == len(rs) and 1 not in s["quiet"] and 2 in s["quiet"]
    assert _offset("2:15") == 135 and _offset("75") == 75 and _offset("1:5") is None and _offset("x") is None
    assert _offset(" 2:15.5 ") == 135.5 and _offset("2:75") is None and _offset("2:15.55") is None
    assert _offset(" " * 50000 + "1" * 50000) is None and _offset("123456") is None


def test_upload_flow(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store, tid, pids, _sent = _setup(app, c, monkeypatch)
    app.extensions["nexus"]["comms_transcribe"] = lambda path: [{"start": 12.0, "end": 14.0, "text": "rotate B now"}]
    assert "Everyone on this recording agreed" in c.get(f"/teams/{tid}/comms").data.decode()
    data = {"match_id_other": MATCH_ID, "offset": "0:10", "audio": (io.BytesIO(b"RIFF....fake"), "comms.wav")}
    r = c.post(f"/teams/{tid}/comms", data=data, content_type="multipart/form-data", follow_redirects=True)
    assert "Tick that everyone" in r.data.decode()                         # no consent: refused
    data = {"match_id_other": MATCH_ID, "offset": "0:10", "consent": "1", "audio": (io.BytesIO(b"RIFF....fake"), "comms.wav")}
    r = c.post(f"/teams/{tid}/comms", data=data, content_type="multipart/form-data", follow_redirects=True)
    page = r.data.decode()
    assert "rotate B now" in page and "words per round" in page and "Quiet rounds" in page
    sr = app.extensions["nexus"]["stats"]
    files = sorted(p.name for p in (sr.team_dir(tid) / "comms").iterdir())
    assert len(files) == 1 and files[0].endswith(".json")                  # the audio is gone, the text stays
    cid = files[0][:-5]
    c.post(f"/teams/{tid}/comms/{cid}/delete")
    assert not list((sr.team_dir(tid) / "comms").iterdir())
    # without faster-whisper: a clear error on the page
    app.extensions["nexus"].pop("comms_transcribe")
    monkeypatch.setattr(cm, "transcribe", lambda path: (_ for _ in ()).throw(RuntimeError("Transcribing needs faster-whisper")))
    data = {"match_id_other": MATCH_ID, "offset": "10", "consent": "1", "audio": (io.BytesIO(b"x"), "c.mp3")}
    r = c.post(f"/teams/{tid}/comms", data=data, content_type="multipart/form-data", follow_redirects=True)
    assert "faster-whisper" in r.data.decode()
