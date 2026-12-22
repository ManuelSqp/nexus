"""Every merged release gets its tag (v5.140.0 and v5.141.0 didn't: their waiting runs were cancelled by the next merge)."""
from pathlib import Path

import yaml

FLOWS = Path(__file__).parents[2] / ".github" / "workflows"


def test_each_merge_has_its_own_tag_run():
    c = yaml.safe_load((FLOWS / "release-tag.yml").read_text())["concurrency"]
    assert "github.sha" in c["group"] and c["cancel-in-progress"] is False
    run = yaml.safe_load((FLOWS / "desktop.yml").read_text())["jobs"]["build"]["steps"][-1]["run"]
    assert '--latest="$latest"' in run and "sort -V" in run
