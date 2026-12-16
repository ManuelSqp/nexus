"""nexus self-update: only releases (vX.Y.Z tags), fast-forward only, a start check, back to the old version on
failure, waits while a coaching job runs. A real git repo with a fake origin; pip and the start check are faked."""
import subprocess
from types import SimpleNamespace as NS

import pytest

from nexus import self_update as su


def git(cwd, *a):
    subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True, text=True)


@pytest.fixture()
def repos(tmp_path, monkeypatch):
    origin = tmp_path / "origin"
    origin.mkdir()
    git(origin, "init", "-q", "-b", "main")
    git(origin, "config", "user.email", "t@t")
    git(origin, "config", "user.name", "t")
    (origin / "v.txt").write_text("5.92.0")
    git(origin, "add", ".")
    git(origin, "commit", "-qm", "5.92.0")
    git(origin, "tag", "v5.92.0")
    server = tmp_path / "server"
    subprocess.run(["git", "clone", "-q", str(origin), str(server)], check=True)
    data = tmp_path / "data"
    data.mkdir()
    calls = []
    monkeypatch.setattr(su, "_pip", lambda repo: calls.append("pip"))
    monkeypatch.setattr(su, "_starts", lambda repo, want: calls.append(f"start {want}"))
    return origin, server, data, calls


def release(origin, v, tag=True):
    (origin / "v.txt").write_text(v)
    git(origin, "commit", "-qam", v)
    if tag:
        git(origin, "tag", f"v{v}")


def test_newest_tag():
    assert su.newest_tag(["v5.9.0", "v5.10.0", "v5.92.1", "junk", "v5.92.0"]) == "v5.92.1"
    assert su.newest_tag([]) is None


def test_up_to_date_and_unreleased_commits_ignored(repos):
    origin, server, data, calls = repos
    release(origin, "5.92.9-dev", tag=False)               # merged, not released: not installed
    st = su.run(server, data, "5.92.0")
    assert st["result"] == "up to date" and not calls and (server / "v.txt").read_text() == "5.92.0"


def test_updates_to_the_newest_release(repos):
    origin, server, data, calls = repos
    release(origin, "5.93.0")
    assert "available" in su.run(server, data, "5.92.0", dry_run=True)["result"] and not calls
    st = su.run(server, data, "5.92.0")
    assert st["result"] == "updated to v5.93.0" and st["previous"] == "5.92.0"
    assert (server / "v.txt").read_text() == "5.93.0" and calls == ["pip", "start 5.93.0"]
    assert (data / su.RESTART_FLAG).read_text() == "v5.93.0" and su.state(data)["latest"] == "v5.93.0"


def test_waits_for_a_running_job(repos):
    origin, server, data, calls = repos
    release(origin, "5.93.0")
    store = NS(jobs_with_status=lambda s: ["job"], get=lambda k: "")
    assert "waits" in su.run(server, data, "5.92.0", store=store)["result"] and not calls


def test_goes_back_when_the_new_version_fails(repos, monkeypatch):
    origin, server, data, calls = repos
    release(origin, "5.93.0")

    def broken(repo, want):
        raise su.UpdateError("the new version doesn't start: SyntaxError")
    monkeypatch.setattr(su, "_starts", broken)
    st = su.run(server, data, "5.92.0")
    assert st["result"] == "failed, 5.92.0 stays in use" and "went back to 5.92.0" in st["error"]
    assert (server / "v.txt").read_text() == "5.92.0" and calls == ["pip", "pip"]       # installed, then the old again
    assert not (data / su.RESTART_FLAG).exists()


def test_refuses_local_changes(repos):
    origin, server, data, calls = repos
    release(origin, "5.93.0")
    (server / "v.txt").write_text("changed by hand")
    st = su.run(server, data, "5.92.0")
    assert "local changes" in st["error"] and (server / "v.txt").read_text() == "changed by hand"


def test_backup_first_and_a_failed_backup_stops_it(repos, monkeypatch):
    origin, server, data, calls = repos
    release(origin, "5.93.0")
    from nexus.web import backup
    monkeypatch.setattr(backup, "run", lambda store: {"ok": False, "error": "disk full"})
    store = NS(jobs_with_status=lambda s: [], get=lambda k: "1" if k == "backup_on" else "")
    st = su.run(server, data, "5.92.0", store=store)
    assert "backup before the update failed: disk full" in st["error"] and not calls
    monkeypatch.setattr(backup, "run", lambda store: {"ok": True, "file": "b.tar.gz"})
    st = su.run(server, data, "5.92.0", store=store)
    assert st["result"] == "updated to v5.93.0" and st["backup"] == "b.tar.gz"


def test_overview_shows_it(app):
    from helpers import setup_admin
    c = setup_admin(app)
    assert "not set up (deploy/nexus-self-update.service)" in c.get("/admin/overview").data.decode()
    su._save(app.extensions["nexus"]["store"].data_dir, {"checked": 1796800000, "result": "up to date", "latest": "v5.93.0"})
    page = c.get("/admin/overview").data.decode()
    assert "up to date" in page and "v5.93.0" in page


def test_only_tags_on_main_are_installed(repos):
    """A tag on a side branch (not made by the release workflow) is skipped, never installed."""
    origin, server, data, calls = repos
    git(origin, "switch", "-q", "-c", "evil")
    release(origin, "9.9.9")
    git(origin, "switch", "-q", "main")
    st = su.run(server, data, "5.92.0")
    assert st["result"] == "up to date (v9.9.9 not on main: skipped)" and st["skipped"] == ["v9.9.9"] and not calls
    assert (server / "v.txt").read_text() == "5.92.0"
    release(origin, "5.93.0")                                # a real release on main still goes in
    st = su.run(server, data, "5.92.0")
    assert st["result"] == "updated to v5.93.0" and st["skipped"] == ["v9.9.9"]
    assert (server / "v.txt").read_text() == "5.93.0"


def test_by_hand_it_says_a_restart_is_needed(tmp_path, monkeypatch, capsys):
    """`nexus self-update` run by hand can't restart the server: it says so while the restart flag is there."""
    from types import SimpleNamespace

    from nexus import cli
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr(su, "run", lambda *a, **k: {"result": "updated to v9.0.0", "error": ""})
    monkeypatch.delenv("INVOCATION_ID", raising=False)
    args = SimpleNamespace(data=str(data), dry_run=False)
    cli.cmd_self_update(None, args)
    assert "Restart needed" not in capsys.readouterr().out          # no flag: nothing to say
    (data / su.RESTART_FLAG).write_text("v9.0.0")
    cli.cmd_self_update(None, args)
    out = capsys.readouterr().out
    assert "Nexus: updated to v9.0.0" in out and "sudo systemctl restart nexus" in out and "Update now" in out
    monkeypatch.setenv("INVOCATION_ID", "abc")                       # run by systemd: it restarts by itself
    cli.cmd_self_update(None, args)
    assert "Restart needed" not in capsys.readouterr().out


def test_restarts_a_server_still_running_an_older_version(repos):
    """5.106.2: the code is current (updated by hand, or the restart after an update didn't happen), but the web
    app still runs the version from before: the update service restarts it."""
    origin, server, data, calls = repos
    su.mark_running(data, "5.91.0")
    st = su.run(server, data, "5.92.0")
    assert "still ran 5.91.0: restarting" in st["result"] and (data / su.RESTART_FLAG).read_text() == "5.92.0"
    (data / su.RESTART_FLAG).unlink()
    su.mark_running(data, "5.92.0")
    assert su.run(server, data, "5.92.0")["result"] == "up to date" and not (data / su.RESTART_FLAG).exists()
    su.mark_running(data, "5.91.0")
    su.run(server, data, "5.92.0", dry_run=True)
    assert not (data / su.RESTART_FLAG).exists()                       # a dry run changes nothing


def test_the_web_app_says_which_version_it_runs(tmp_path):
    from nexus import __version__
    from nexus.web import create_app
    create_app(tmp_path / "d", start_workers=False)
    assert su.running_version(tmp_path / "d") == ""                     # tests and tools: not the server
    (tmp_path / "e").mkdir()
    su.mark_running(tmp_path / "e", __version__)                       # what create_app does on the server
    assert su.running_version(tmp_path / "e") == __version__


def test_backup_before_an_update_once_a_day_by_default():
    import json
    import time as _t
    now = _t.time()

    def store(**kv):
        d = {"backup_on": "1", **kv}
        return NS(get=lambda k: d.get(k, ""))
    fresh = json.dumps({"ok": True, "at": now - 3600})
    old = json.dumps({"ok": True, "at": now - 2 * 86400})
    failed = json.dumps({"ok": False, "at": now - 60})
    assert su.backup_first(store(), now)                                   # no backup yet
    assert not su.backup_first(store(backup_last=fresh), now)              # one from an hour ago covers it
    assert su.backup_first(store(backup_last=old), now) and su.backup_first(store(backup_last=failed), now)
    assert su.backup_first(store(backup_last=fresh, backup_before_update="always"), now)
    assert not su.backup_first(store(backup_before_update="never"), now)
    assert not su.backup_first(store(backup_on="0", backup_before_update="always"), now)   # backups off: none


def test_the_setting_is_saved(app):
    from helpers import setup_admin
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    assert store.get("backup_before_update") == "day" and 'name="backup_before_update"' in c.get("/settings?page=server").data.decode()
    c.post("/settings", data={"backup_keep": "14", "backup_on": "1", "backup_before_update": "never"})
    assert store.get("backup_before_update") == "never"
    c.post("/settings", data={"backup_keep": "14", "backup_on": "1", "backup_before_update": "bogus"})
    assert store.get("backup_before_update") == "never"
