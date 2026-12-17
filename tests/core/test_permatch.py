"""5.128: per-match results kept in memory, the ghost index read once, a failed match list kept briefly."""
import json
import os

from nexus.stats import ghost, permatch


def test_cached_until_the_file_changes(tmp_path):
    permatch.clear()
    f = tmp_path / "m.json"
    f.write_text("{}")
    calls = []
    work = lambda: (calls.append(1) or "v1", True)                     # noqa: E731
    assert permatch.cached("k", f, "me", work) == "v1" and permatch.cached("k", f, "me", work) == "v1"
    assert len(calls) == 1
    permatch.cached("k", f, "someone else", work)
    assert len(calls) == 2                                              # other key: worked out again
    f.write_text('{"x": 1}')
    os.utime(f, ns=(1, 1))
    permatch.cached("k", f, "me", work)
    assert len(calls) == 3                                              # the file changed
    permatch.cached("k", f, "x", lambda: ("tmp", False))
    assert permatch.cached("k", f, "x", lambda: ("again", False)) == "again"   # keep=False isn't kept


def test_ghost_index_read_once_and_starts(tmp_path, monkeypatch):
    d = tmp_path / ghost.DIR
    d.mkdir()
    g = {"m": "a", "r": 0, "p": "x", "path": [[float(t), 0.1 * t, 0.2] for t in range(20)]}
    (d / "a.json").write_text(json.dumps({"v": ghost.VERSION, "rounds": [g]}))
    first = ghost.all_rounds(tmp_path)
    assert first[0]["start"][2] == (0.2, 0.2)
    reads = []
    real = type(d / "a.json").read_text
    monkeypatch.setattr(type(d / "a.json"), "read_text", lambda self, *a, **k: reads.append(self) or real(self, *a, **k))
    ghost.all_rounds(tmp_path)
    assert not reads                                                    # unchanged: not read again
    h = dict(g, path=[[float(t), 0.1 * t + 0.01, 0.2] for t in range(20)])
    assert abs(ghost.start_gap(first[0], h) - 0.01) < 1e-9


def test_failed_match_list_kept_briefly(app, monkeypatch):
    from helpers import add_profile, setup_admin
    from nexus import pipeline
    from nexus.henrik import HenrikError
    c = setup_admin(app)
    pid = add_profile(c)
    calls = []

    def fail(*a, **k):
        calls.append(1)
        raise HenrikError("HenrikDev is down")
    monkeypatch.setattr(pipeline, "history", fail)
    assert "HenrikDev is down" in c.get(f"/profiles/{pid}").data.decode()
    assert "HenrikDev is down" in c.get(f"/profiles/{pid}").data.decode()
    assert len(calls) == 1
    c.get(f"/profiles/{pid}?refresh=1")
    assert len(calls) == 2                                              # Refresh still asks
