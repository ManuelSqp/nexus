"""The deploy files and docs carry placeholders, not one server's user and folders; install-services.sh fills them in."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PERSONAL = ("sysadmin", "valcoach-v2", "/home/")


def test_units_use_the_placeholders():
    units = sorted((ROOT / "deploy").glob("*.service"))
    assert units
    for u in units:
        s = u.read_text()
        assert not [w for w in PERSONAL if w in s], u.name
        assert "User=nexus\n" in s and "Group=nexus\n" in s and "WorkingDirectory=/opt/nexus\n" in s, u.name
        assert f"install-services.sh {u.stem}" in s, u.name


def test_docs_have_no_server_paths():
    for p in [*(ROOT / "docs").glob("*.md"), ROOT / "README.md", ROOT / "CONTRIBUTING.md"]:
        assert not [w for w in ("sysadmin", "valcoach-v2") if w in p.read_text()], p.name


def test_install_script_parses():
    assert subprocess.run(["sh", "-n", str(ROOT / "deploy" / "install-services.sh")], check=False).returncode == 0
