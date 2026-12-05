"""5.28: the comms review's match picker: everyone's matches in the team (each once, who of you played it, "team"
when two or more did), by day, newest first; the recording finds the matches in it (its file name's time, or its
length and when it was saved) and says where the picked one starts."""
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from helpers import setup_admin
from test_discord_bot import _setup

ROOT = Path(__file__).parents[2]
NODE = shutil.which("node")
TPL = ROOT / "nexus/web/templates/team_comms.html"


def _rows(sr, pid, games):
    gs = sr.games(pid)
    data = gs.load()
    data["games"] = {g["match_id"]: g for g in games}
    gs.save(data)


def _g(mid, at, map_name="Ascent", score="13-9", queue="premier"):
    return {"match_id": mid, "started_at": at, "map": map_name, "score": score, "queue": queue}


A = "a" * 8 + "-1111-2222-3333-" + "4" * 12
B = "b" * 8 + "-1111-2222-3333-" + "4" * 12
C = "c" * 8 + "-1111-2222-3333-" + "4" * 12


def test_everyones_matches(app, monkeypatch):  # noqa: F811
    c = setup_admin(app)
    store, tid, pids, _sent = _setup(app, c, monkeypatch)
    assert len(pids) >= 2
    sr = app.extensions["nexus"]["stats"]
    _rows(sr, pids[0], [_g(A, "2026-12-04T19:17:00Z"), _g(B, "2026-12-03T18:00:00Z", "Bind", "9-13", "competitive")])
    _rows(sr, pids[1], [_g(A, "2026-12-04T19:17:00Z"), _g(C, "2026-12-05T20:30:00.000Z", "Lotus", "13-11", "unrated")])
    page = c.get(f"/teams/{tid}/comms").data.decode()
    names = [store.profile(p).name for p in pids[:2]]
    ts = int(datetime.fromisoformat("2026-12-04T19:17:00+00:00").timestamp())
    assert page.index(f'value="{C}"') < page.index(f'value="{A}"') < page.index(f'value="{B}"')      # newest first
    assert f'value="{A}" data-start="{ts}"' in page and f"{names[0]}, {names[1]} · team</option>" in page
    assert f"Bind · 9-13 · competitive · {names[0]}</option>" in page and "<optgroup label=" in page
    day = datetime.fromisoformat("2026-12-04T19:17:00+00:00").astimezone().strftime("%d.%m.%Y")
    assert f'<optgroup label="{day}">' in page and 'id="cm-rec"' in page and 'id="cm-when"' in page
    assert page.count(f'value="{A}"') == 1                                     # once, though both played it


@pytest.mark.skipif(not NODE, reason="needs node")
def test_recording_finds_its_matches():
    """The page's script with a tiny fake page: a session recording named by Medal finds the two matches in it."""
    src = TPL.read_text().split("<script>", 1)[1].split("</script>", 1)[0]
    t0 = datetime(2026, 12, 4, 19, 0).timestamp()
    js = """
const opts = [%s];
const mk = (v, s) => ({value: v, dataset: {start: String(s)}, textContent: v, classList: {toggle() {}}});
const options = opts.map(([v, s]) => mk(v, s));
const sel = {options, value: options[0].value, get selectedOptions() { return [options.find(o => o.value === this.value)]; },
             addEventListener(e, f) { this.on = f; }};
const el = id => ({textContent: id === 'cm-when' ? 'When the barriers drop' : ''});
const els = {'cm-rec': el('cm-rec'), 'cm-when': el('cm-when')};
const input = {files: [{name: 'Valorant 2026-12-04 19-00.mp4', type: 'video/mp4', lastModified: 0}], addEventListener(e, f) { this.on = f; }};
global.document = {querySelector: q => (q.includes('audio') ? input : sel), getElementById: id => els[id],
                   createElement: () => { const o = {}; setTimeout(() => o.onloadedmetadata && (o.duration = 7200, o.onloadedmetadata()), 1); return o; }};
URL.createObjectURL = () => 'blob:x'; URL.revokeObjectURL = () => {};
%s
input.on().then(() => { console.log(JSON.stringify({value: sel.value, rec: els['cm-rec'].textContent, when: els['cm-when'].textContent})); process.exit(0); });
""" % (",".join(f'["{v}", {int(s)}]' for v, s in (("late", t0 + 3 * 3600), ("two", t0 + 3000), ("one", t0 + 300), ("old", t0 - 86400))), src)
    out = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout)
    assert r["value"] == "one" and r["rec"].startswith("2 of your matches are in this recording")
    assert "This match started about 5:00 into the recording" in r["when"]


@pytest.mark.skipif(not NODE, reason="needs node")
def test_only_blob_urls_reach_the_media_element():
    """5.28.1 (CodeQL): the media element only ever gets the file's own blob: URL; anything else is never loaded."""
    src = TPL.read_text().split("<script>", 1)[1].split("</script>", 1)[0]
    js = """
const made = [];
const sel = {options: [], value: '', get selectedOptions() { return []; }, addEventListener() {}};
const els = {'cm-rec': {textContent: ''}, 'cm-when': {textContent: ''}};
const input = {files: [{name: 'voice.mp3', type: 'audio/mpeg', lastModified: 0}], addEventListener(e, f) { this.on = f; }};
global.document = {querySelector: q => (q.includes('audio') ? input : sel), getElementById: id => els[id],
                   createElement: () => { const o = {}; made.push(o); return o; }};
const urls = ['javascript:alert(1)', 'blob:http://x/1'];
URL.createObjectURL = () => urls.shift(); URL.revokeObjectURL = () => {};
%s
input.on().then(() => input.on()).then(() => { console.log(JSON.stringify(made.map(o => o.src || null))); process.exit(0); });
setTimeout(() => made.forEach(o => o.onloadedmetadata && (o.duration = 60, o.onloadedmetadata())), 5);
""" % src
    out = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [None, "blob:http://x/1"]


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("A whole session works too: pick it, then the match.", "Everyone's matches in the team, the newest first. Or paste a match ID:",
              "This match started about #:# into the recording: round 1 starts a minute or two after that.",
              "By its time, this match isn't in the recording.", "No time in its name: pick the match yourself.",
              "# of your matches are in this recording (✓).", "None of your matches is in this recording (by its time).", "team"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 28, 0)
    assert "## 5.28.0" in (ROOT / "CHANGELOG.md").read_text()
