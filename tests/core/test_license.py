"""Nexus is AGPL-3.0-or-later: the license file, the package metadata and the source link in Help (section 13)."""
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from helpers import setup_admin  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def test_license_file_and_metadata():
    text = (ROOT / "LICENSE").read_text()
    assert text.lstrip().startswith("GNU AFFERO GENERAL PUBLIC LICENSE") and "Version 3, 19 November 2007" in text
    assert "END OF TERMS AND CONDITIONS" in text
    for p in (ROOT / "pyproject.toml", ROOT / "desktop" / "pyproject.toml"):
        assert tomllib.loads(p.read_text())["project"]["license"] == {"text": "AGPL-3.0-or-later"}, p


def test_every_page_links_to_its_source(app):
    from nexus import __version__
    page = setup_admin(app).get("/").data.decode()
    assert f'href="https://github.com/ManuelSqp/nexus/tree/v{__version__}"' in page and "Source code" in page
