"""Every file the web app serves is in the installed package (pyproject.toml, package-data).

`pip install -e .` reads the folders directly, so a file missing from package-data only shows up in a normal install
(the Dockerfile's `pip install .`): there the page loads without it. setuptools reads the patterns as globs, where `*`
doesn't cross a folder, so a new folder under static/ needs its own pattern."""
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[2]


def test_static_and_templates_are_packaged():
    patterns = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["setuptools"]["package-data"]["nexus"]
    pkg = ROOT / "nexus"
    packaged = {p for pattern in patterns for p in pkg.glob(pattern)}
    served = [p for folder in ("web/static", "web/templates") for p in (pkg / folder).rglob("*")
              if p.is_file() and "__pycache__" not in p.parts]
    missing = sorted(str(p.relative_to(pkg)) for p in served if p not in packaged)
    assert not missing, f"not in package-data ({len(missing)}): {missing[:5]}"
    assert any(p.parent.name == "pages" for p in packaged)        # the pages' own styles
