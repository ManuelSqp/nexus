"""Today: the practice lines of the newest coached report, ticked off one by one."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, setup_admin  # noqa: E402

from nexus.web import today as td  # noqa: E402


def _report(tmp_path, issues, name="r.json"):
    p = tmp_path / name
    p.write_text(json.dumps({"meta": {"map": "Bind", "started_at": "2026-12-12T20:00:00Z"},
                             "coaching": {"issues": issues}}))
    return str(p)


def test_today_shows_and_ticks_off_the_plan(app, tmp_path, monkeypatch):
    from nexus.web.store import now
    c = setup_admin(app)
    pid = add_profile(c)
    store = app.extensions["nexus"]["store"]
    issues = [{"title": "Untraded deaths", "practice": "trade drill on Bind A, 10 min"},
              {"title": "Comms", "practice": ""},
              {"title": "Retakes", "practice": "retake drill B"}]
    jobs = [SimpleNamespace(id="old", status="done", json_path=_report(tmp_path, issues[:1], "old.json"), created_at=now()),
            SimpleNamespace(id="q", status="queued", json_path="", created_at=now())]
    jobs.insert(0, SimpleNamespace(id="j1", status="done", json_path=_report(tmp_path, issues), created_at=now()))
    monkeypatch.setattr(store, "jobs", lambda p, limit=50: jobs)
    page = c.get(f"/profiles/{pid}/today").data.decode()
    assert 'id="practice"' in page and "trade drill on Bind A, 10 min" in page and "retake drill B" in page
    assert "Comms" not in page and page.count("/today/practice/j1/") == 2           # no line without a practice
    r = c.post(f"/profiles/{pid}/today/practice/j1/1")
    assert r.status_code == 302
    page = c.get(f"/profiles/{pid}/today").data.decode()
    assert "<s><b>Retakes</b>" in page and ">Undo<" in page
    c.post(f"/profiles/{pid}/today/practice/j1/1")                                     # untick
    assert "<s>" not in c.get(f"/profiles/{pid}/today").data.decode()
    assert c.post(f"/profiles/{pid}/today/practice/old/0").status_code == 404         # only the newest report
    assert c.post(f"/profiles/{pid}/today/practice/j1/9").status_code == 404


def test_an_old_report_isnt_shown(app, tmp_path, monkeypatch):
    c = setup_admin(app)
    pid = add_profile(c)
    store = app.extensions["nexus"]["store"]
    j = SimpleNamespace(id="j1", status="done", json_path=_report(tmp_path, [{"title": "x", "practice": "y"}]),
                        created_at="2026-01-01T10:00:00+00:00")
    monkeypatch.setattr(store, "jobs", lambda p, limit=50: [j])
    assert td.practice_plan(store, app.extensions["nexus"]["stats"], pid) is None
    assert 'id="practice"' not in c.get(f"/profiles/{pid}/today").data.decode()
