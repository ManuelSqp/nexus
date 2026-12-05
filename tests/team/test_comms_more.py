"""5.37: comms review, more: where round 1 really starts, from the talk (people speak right after kills); lining a
review up again (typed, or the suggested start); the team's comms over its reviews; a notification when it's done."""
import io

from helpers import MATCH_ID, setup_admin
from test_discord_bot import _setup

from nexus.pipeline import load_match_from_file
from nexus.stats import comms as cm


def _talk(rs, offset):
    """A line 1.5 s after every kill (as recorded with round 1 at `offset`), plus some chatter between."""
    segs = [{"start": offset + k + 1.5, "end": offset + k + 3, "text": "one down"} for r in rs for k in r["kills_s"]]
    segs += [{"start": offset + r["start_s"] + 20, "end": offset + r["start_s"] + 22, "text": "default"} for r in rs]
    return sorted(segs, key=lambda s: s["start"])


def test_suggest_offset(synthetic):
    m = load_match_from_file(synthetic["match"])
    rs = cm.rounds_of(m, m.teams[0])
    assert sum(len(r["kills_s"]) for r in rs) >= cm.SUGGEST_MIN_KILLS
    s = cm.suggest_offset(_talk(rs, 130.0), rs, guess=100.0)
    assert s["sure"] and abs(s["offset"] - 130) <= 1 and s["hits"] >= 0.8 * s["kills"]
    assert abs(cm.suggest_offset(_talk(rs, 130.0), rs)["offset"] - 130) <= 1           # no guess: searched everywhere
    assert cm.suggest_offset(_talk(rs, 130.0)[:5], rs) is None                           # too little talk


def test_trend():
    mk = lambda i, words, quiet, first: {"id": f"c{i}", "status": "done", "created": i, "map": "Ascent",
                                         "summary": {"rounds": 10, "words_per_round": words, "quiet": list(range(quiet)),
                                                     "called_first_pct": first}}
    t = cm.trend([mk(i, 5 + i, 6 - i, 40 + 5 * i) for i in range(6)] + [{"id": "x", "status": "error"}])
    assert len(t["rows"]) == 6 and t["last"]["words"] == 9.0 and t["before"]["words"] == 6.0
    assert t["last"]["quiet_pct"] < t["before"]["quiet_pct"] and t["last"]["first_pct"] == 60.0
    assert cm.trend([mk(1, 5, 1, None)])["before"] is None


def test_suggest_realign_trend_and_push(app, monkeypatch, synthetic):  # noqa: F811
    c = setup_admin(app)
    store, tid, pids, _sent = _setup(app, c, monkeypatch)
    rs = cm.rounds_of(load_match_from_file(synthetic["match"]), load_match_from_file(synthetic["match"]).teams[0])
    app.extensions["nexus"]["comms_transcribe"] = lambda path: _talk(rs, 130.0)
    data = {"match_id_other": MATCH_ID, "offset": "1:40", "consent": "1", "audio": (io.BytesIO(b"RIFF"), "comms.wav")}
    page = c.post(f"/teams/{tid}/comms", data=data, content_type="multipart/form-data", follow_redirects=True).data.decode()
    import re
    assert re.search(r"The talk lines up better with round 1 at <b>2:(09|10|11)</b> than at <b>1:40</b>", page)
    sr = app.extensions["nexus"]["stats"]
    cid = next(p.stem for p in (sr.team_dir(tid) / "comms").glob("*.json"))
    me = store.user_by_name("manuel")
    assert any(x["title"] == "Comms review ready" for x in store.inbox(me.id))
    page = c.post(f"/teams/{tid}/comms/{cid}/offset", data={"use": "suggest"}, follow_redirects=True).data.decode()
    assert re.search(r"Lined up again: round 1 at 2:(09|10|11)\.", page) and "lines up better" not in page
    page = c.post(f"/teams/{tid}/comms/{cid}/offset", data={"offset": "2:00"}, follow_redirects=True).data.decode()
    assert "Lined up again: round 1 at 2:00." in page
    assert c.post(f"/teams/{tid}/comms/{cid}/offset", data={"offset": "x"}, follow_redirects=True).data.decode().count("like 2:15")
    # a second review: the page shows the comms over time
    data = {"match_id_other": MATCH_ID, "offset": "2:10", "consent": "1", "audio": (io.BytesIO(b"RIFF"), "c2.wav")}
    c.post(f"/teams/{tid}/comms", data=data, content_type="multipart/form-data")
    page = c.get(f"/teams/{tid}/comms").data.decode()
    assert 'id="comms-trend"' in page and "the transcript doesn't tell who speaks" in page


def test_texts_and_version():
    import json
    from pathlib import Path

    import nexus
    root = Path(__file__).parents[2]
    de = json.loads((root / "nexus/i18n/de.json").read_text())
    for k in ("Your comms over time", "Use it", "Line it up again", "Comms review ready", "Model comparison done"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 37, 0)
    assert "## 5.37.0" in (root / "CHANGELOG.md").read_text()
