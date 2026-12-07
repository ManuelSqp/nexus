"""5.45: search every comms transcript of the team: all words in the line, "in quotes" together, case and accents
don't matter; each hit links to its round."""
import io
import json
from pathlib import Path

from helpers import MATCH_ID, setup_admin
from test_discord_bot import _setup

from nexus.stats import comms as cm

ROOT = Path(__file__).parents[2]


def _rev(i, lines, status="done"):
    return {"id": f"c{i}", "status": status, "created": i, "map": "Ascent",
            "rounds": [{"number": 3, "won": False, "lines": [{"t": 12.0 + k, "text": x} for k, x in enumerate(lines)]}]}


def test_search():
    revs = [_rev(1, ["B main one down", "rotate A"]), _rev(2, ["Über B Main pushen", "one in B long"]),
            _rev(3, ["b main"], status="error")]
    hits = cm.search(revs, "b main")
    assert [h["text"] for h in hits] == ["Über B Main pushen", "B main one down"]       # newest first, not the failed one
    assert hits[0]["id"] == "c2" and hits[0]["round"] == 3 and hits[0]["t"] == 12.0
    assert [h["text"] for h in cm.search(revs, "uber")] == ["Über B Main pushen"]      # accents don't matter
    assert [h["text"] for h in cm.search(revs, '"one down"')] == ["B main one down"]
    assert cm.search(revs, '"down one"') == [] and cm.search(revs, "  ") == []
    many = [_rev(i, ["go go"] * 50) for i in range(10)]
    assert len(cm.search(many, "go")) == cm.SEARCH_MAX


def test_page(app, monkeypatch):
    c = setup_admin(app)
    store, tid, pids, _sent = _setup(app, c, monkeypatch)
    app.extensions["nexus"]["comms_transcribe"] = lambda path: [{"start": 75 + 30 * k, "end": 77 + 30 * k, "text": x}
                                                                for k, x in enumerate(["push B main now", "one down B main", "rotate"])]
    data = {"match_id_other": MATCH_ID, "offset": "1:00", "consent": "1", "audio": (io.BytesIO(b"RIFF"), "c.wav")}
    c.post(f"/teams/{tid}/comms", data=data, content_type="multipart/form-data")
    page = c.get(f"/teams/{tid}/comms?q=b+main").data.decode()
    sec = page.split('id="comms-search"', 1)[1].split("</section>", 1)[0]
    assert "2 lines" in sec and "push B main now" in sec and "one down B main" in sec and "rotate" not in sec
    assert f"/teams/{tid}/comms/" in sec and "#r" in sec
    assert "Nothing found." in c.get(f"/teams/{tid}/comms?q=zzz").data.decode()


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Search the comms", "Nothing found.", "# lines"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 45, 0)
    assert "## 5.45.0" in (ROOT / "CHANGELOG.md").read_text()
