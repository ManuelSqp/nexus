"""5.130.4: the version number is in four places (AGENTS.md): pyproject.toml, nexus/__init__.py, the desktop app and
the README. They must agree, or the update check, the desktop app's "newer server" hint and the README tell different
stories. The CHANGELOG's newest version is the same one too."""
import re
from pathlib import Path

ROOT = Path(__file__).parents[2]


def _one(path: str, pattern: str) -> str:
    found = re.findall(pattern, (ROOT / path).read_text(encoding="utf-8"), re.M)
    assert len(found) == 1, f"{path}: expected one version, found {found}"
    return found[0]


def test_all_four_versions_agree():
    versions = {
        "pyproject.toml": _one("pyproject.toml", r'^version = "([^"]+)"'),
        "nexus/__init__.py": _one("nexus/__init__.py", r'^__version__ = "([^"]+)"'),
        "desktop/nexus_desktop/__init__.py": _one("desktop/nexus_desktop/__init__.py", r'^__version__ = "([^"]+)"'),
        "README.md": _one("README.md", r"\*\*Version ([0-9][^*]*)\*\*"),
    }
    assert len(set(versions.values())) == 1, versions


def test_changelog_newest_is_the_current_version():
    import nexus
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    newest = re.search(r"^## (\d+\.\d+\.\d+)\s*$", text, re.M)
    assert newest and newest.group(1) == nexus.__version__, (newest and newest.group(1), nexus.__version__)
