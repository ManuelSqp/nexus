"""5.164.0: the swipe test on Mouse & monitor: the sens at which a comfortable swipe is a half turn, to start PSA from."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from helpers import add_profile, setup_admin
from nexus.stats import trainer as tr

STATIC = Path(__file__).parents[2] / "nexus/web/static"
NODE = shutil.which("node")


@pytest.mark.skipif(not NODE, reason="needs node")
def test_the_sens_turns_the_swipe_into_a_half_turn():
    code = f"const GF = require({json.dumps(str(STATIC / 'gunfeel.js'))}); console.log(JSON.stringify([GF.sensFor(6299.2), GF.sensFor(6299.2, 360), GF.sensFor(0)]))"
    half, full, none = json.loads(subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=30, check=True).stdout)
    assert (half, full, none) == (0.408, 0.816, None)                          # 20 cm at 800 DPI
    assert tr.numbers({"sens": half, "dpi": 800})["cm360"] == 40.0             # so a full turn is two swipes


def test_the_page_and_the_psa_start(app):
    c = setup_admin(app)
    pid = add_profile(c)
    page = c.get(f"/profiles/{pid}/gear").get_data(as_text=True)
    assert 'id="gc-sw-pad"' in page and page.index("gunfeel.js") < page.index("gearcheck.js") and f"/profiles/{pid}/trainer/psa" in page
    psa = c.get(f"/profiles/{pid}/trainer/psa?base=0.408").get_data(as_text=True)
    assert 'value="0.408"' in psa and "Your sens from the swipe test" in psa
    for bad in ("", "?base=", "?base=nan", "?base=-1", "?base=x"):
        psa = c.get(f"/profiles/{pid}/trainer/psa{bad}").get_data(as_text=True)
        assert 'value="0.4"' in psa and "Your sens in VALORANT now" in psa, bad
