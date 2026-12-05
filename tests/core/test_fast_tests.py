"""5.41: the test suite doesn't wait: HenrikDev's retry waits don't sleep in tests (conftest.py), and the page-script
tests end as soon as they have their answer."""
import time
from pathlib import Path

from nexus import henrik

ROOT = Path(__file__).parents[2]


def test_henrik_waits_dont_sleep():
    msgs = []
    c = henrik.HenrikClient.__new__(henrik.HenrikClient)
    c.on_wait = msgs.append
    t = time.perf_counter()
    c._wait(30, "HenrikDev error 503, retrying")
    assert time.perf_counter() - t < 0.5 and msgs == ["  … HenrikDev error 503, retrying, waiting 30 s"]


def test_version():
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 41, 0)
    assert "## 5.41.0" in (ROOT / "CHANGELOG.md").read_text()
