"""5.95: files in data/ are written in one step (nexus/atomic.py), never half."""
import json
import re
from pathlib import Path

import pytest

from nexus import atomic

ROOT = Path(__file__).resolve().parents[2] / "nexus"


def test_write_json_and_text(tmp_path):
    p = tmp_path / "votes.json"
    atomic.write_json(p, {"votes": ["ü"]}, ensure_ascii=False)
    assert json.loads(p.read_text(encoding="utf-8")) == {"votes": ["ü"]}
    atomic.write_text(p, "new")
    assert p.read_text() == "new" and [x.name for x in tmp_path.iterdir()] == ["votes.json"]


def test_a_failed_write_keeps_the_old_file(tmp_path):
    p = tmp_path / "labels.json"
    atomic.write_json(p, {"old": True})
    with pytest.raises(TypeError):
        atomic.write_json(p, {"bad": object()})          # fails before anything is written
    with pytest.raises(OSError):
        atomic.write_text(tmp_path / "no-such-dir" / "x.json", "{}")
    assert json.loads(p.read_text()) == {"old": True}


def test_a_crash_mid_write_keeps_the_old_file(tmp_path, monkeypatch):
    p = tmp_path / "settings.json"
    atomic.write_json(p, {"v": 1})

    def boom(*a):
        raise OSError("disk full")
    monkeypatch.setattr(atomic.os, "replace", boom)
    with pytest.raises(OSError):
        atomic.write_json(p, {"v": 2})
    assert json.loads(p.read_text()) == {"v": 1} and [x.name for x in tmp_path.iterdir()] == ["settings.json"]


def test_no_new_direct_json_writes():
    """A file written with .write_text(json.dumps(...)) can be left half-written; use atomic.write_json."""
    bad = [f"{p.relative_to(ROOT)}:{n}" for p in ROOT.rglob("*.py") if p.name != "atomic.py"
           for n, line in enumerate(p.read_text().splitlines(), 1)
           if re.search(r"\.write_text\(json\.dumps\(", line) and "tmp" not in line]
    assert not bad, bad
