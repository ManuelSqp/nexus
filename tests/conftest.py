"""Shared fixtures (5.10).

- `synthetic`: a synthetic match, its map/agent cache and a short synthetic VOD. Building the VOD takes about 30 s, so
  it's built once and kept in a cache folder (keyed by synth.py's contents); every test module gets its own copy.
- `app`: a fresh Nexus with that match, a recordings folder and test settings.

Tests that decode video, build 3D maps or run whole coaching jobs are marked `slow`: `pytest -m "not slow"` skips them."""
import hashlib
import os
import pickle
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

TESTS = Path(__file__).parent
for d in [TESTS, *sorted(p for p in TESTS.iterdir() if p.is_dir() and not p.name.startswith(("_", ".")))]:
    sys.path.insert(0, str(d))                  # helpers.py, synth.py and the area folders import each other
import synth  # noqa: E402

from helpers import prepare_data  # noqa: E402

CACHE = Path(os.environ.get("NEXUS_TEST_CACHE") or Path(tempfile.gettempdir()) / "nexus-test-cache")


def _key(**kw) -> str:
    h = hashlib.sha256((TESTS / "synth.py").read_bytes())
    h.update(repr(sorted(kw.items())).encode())
    return h.hexdigest()[:16]


def cached_synth(dest: Path, with_vod: bool = True, n_rounds: int = 6) -> dict:
    """synth.write_all, built once per version of synth.py and copied into `dest`."""
    src = CACHE / _key(with_vod=with_vod, n_rounds=n_rounds)
    if not (src / "out.pickle").exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="build-", dir=CACHE))
        out = synth.write_all(tmp / "files", with_vod=with_vod, n_rounds=n_rounds)
        rel = {k: (str(Path(v).relative_to(tmp / "files")) if isinstance(v, Path) else v) for k, v in out.items()}
        (tmp / "out.pickle").write_bytes(pickle.dumps(rel))
        try:
            os.replace(tmp, src)                  # atomic: another worker may have finished first
        except OSError:
            shutil.rmtree(tmp, ignore_errors=True)
    rel = pickle.loads((src / "out.pickle").read_bytes())
    shutil.copytree(src / "files", dest, dirs_exist_ok=True)
    return {k: (dest / v if isinstance(v, str) and k in ("match", "cache", "vod") else v) for k, v in rel.items()}


@pytest.fixture(scope="module")
def synthetic(tmp_path_factory):
    return cached_synth(tmp_path_factory.mktemp("websynth"), with_vod=True, n_rounds=6)


@pytest.fixture(autouse=True)
def _no_henrik_waits(monkeypatch):
    """5.41: HenrikDev's retry waits don't sleep in the tests. Tests that end up asking the real HenrikDev (with the
    fake key) waited 5 to 20 s per retry without network: 50 s and more per test. The message still goes out."""
    from nexus import henrik

    def _wait(self, seconds, why):
        if self.on_wait:
            try:
                self.on_wait(f"  … {why}, waiting {seconds:.0f} s")
            except Exception:
                pass
    monkeypatch.setattr(henrik.HenrikClient, "_wait", _wait)


@pytest.fixture()
def app(tmp_path, synthetic, monkeypatch):
    from nexus import henrik
    from nexus.web import create_app

    def _offline(client, name, tag):          # 5.24.1: no Riot ID check against HenrikDev (tests that need it fake it)
        raise henrik.HenrikError(henrik.OFFLINE)
    monkeypatch.setattr(henrik, "account", _offline)
    data = tmp_path / "data"
    prepare_data(data, synthetic)
    vods = tmp_path / "recordings" / "Valorant"
    vods.mkdir(parents=True)
    shutil.copy(synthetic["vod"], vods / "Valorant 2026-10-20 19-17.mp4")
    app = create_app(data)
    app.config["TESTING"] = True
    store = app.extensions["nexus"]["store"]
    store.set("henrik_api_key", "HDEV-test")
    store.set("minimap_roi", ", ".join(map(str, synth.MM_ROI)))
    store.set("killfeed_roi", ", ".join(map(str, synth.KF_ROI)))
    store.set("sample_fps", "2")
    store.set("search_provider", "")          # no web search from tests (tests that need it fake it)
    app.recordings = str(tmp_path / "recordings")
    yield app
    app.extensions["nexus"]["runner"].shutdown()
