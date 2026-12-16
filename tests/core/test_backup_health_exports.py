"""5.2: the backup restore test, health page and /healthz, exports, team managers, the match cache clean-up."""
import io
import json
import os
import sys
import tarfile
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from helpers import ADMIN_PW, add_profile, setup_admin  # noqa: E402,F401

from nexus.web import apphealth as wah  # noqa: E402
from nexus.web import backup as bk  # noqa: E402


def test_restore_test_and_backups(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    add_profile(c)
    assert bk.verify_newest(store)["error"] == "No backup to test yet."
    res = bk.run(store, verify_after=True)
    assert res["ok"]
    v = bk.last_verify(store)
    assert v["ok"] and v["file"] == res["file"] and v["users"] == 1 and v["profiles"] == 1 and v["files"] >= 1
    page = c.get("/settings?page=server").data.decode()
    assert "Test the newest backup" in page and "reads back whole" in page and f"/admin/backups/{res['file']}" in page
    assert c.get(f"/admin/backups/{res['file']}").status_code == 200
    assert c.get("/admin/backups/../nexus.db").status_code == 404 and c.get("/admin/backups/nope.tar.gz").status_code == 404
    r = c.post("/settings/backup-verify")
    assert r.status_code == 302
    # a broken archive and one without a database
    bad = bk.backup_dir(store) / "nexus-backup-2099-01-01_0400.tar.gz"
    bad.write_bytes(open(bk.backup_dir(store) / res["file"], "rb").read()[:300])
    v = bk.verify(bad)
    assert not v["ok"] and v["error"]
    nodb = bk.backup_dir(store) / "x.tar.gz"
    with tarfile.open(nodb, "w:gz") as t:
        data = b"hello"
        ti = tarfile.TarInfo("profiles/1/a.json")
        ti.size = len(data)
        t.addfile(ti, io.BytesIO(data))
    assert bk.verify(nodb)["error"].endswith("the archive has no nexus.db")
    assert bk.verify_newest(store)["ok"] is False                     # the newest is the broken one
    r = c.post("/admin/backups/new")
    assert r.status_code == 302 and "/admin/backups/nexus-backup-" in r.headers["Location"]


def test_health_and_healthz(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    page = c.get("/admin/health").data.decode()
    assert "Checks" in page and "No backup yet" in page and "/healthz" in page
    anon = app.test_client()
    r = anon.get("/healthz")
    assert r.status_code in (200, 503) and set(r.get_json()) == {"ok"}
    from nexus.web import ops
    items = ops.checks(app, app.extensions["nexus"]["store"], time.time())
    keys = {i["key"] for i in items}
    assert {"ticks", "henrik", "disk", "backup", "restore", "ffmpeg"} <= keys
    assert ops.summary([{"state": "ok"}, {"state": "warn"}]) == "warn" and ops.summary([{"state": "bad"}]) == "bad"
    assert "Health" in c.get("/admin/overview").data.decode()


def test_export(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    uid = store.user_by_name("manuel").id
    tid = store.create_team(uid, "Squad")
    store.update_team(tid, discord={"prep_url": "https://discord.com/api/webhooks/1/secret", "weekly_day": 1})
    d = store.profile_dir(pid)
    d.mkdir(parents=True, exist_ok=True)
    (d / "notes.json").write_text('{"x": 1}')
    (d / "big.mp4").write_bytes(b"x")
    assert "Download my data" in c.get("/account").data.decode()
    r = c.get("/account/export")
    assert r.status_code == 200 and r.mimetype == "application/zip"
    z = zipfile.ZipFile(io.BytesIO(r.data))
    names = z.namelist()
    assert "account.json" in names and "README.txt" in names and "notifications.json" in names
    assert any(n.endswith("/files/notes.json") for n in names) and not any(n.endswith(".mp4") for n in names)
    team = json.loads(z.read(next(n for n in names if n.endswith("team.json"))))
    assert team["discord"]["prep_url"] == "(left out)" and team["discord"]["weekly_day"] == 1
    assert "password" not in z.read("account.json").decode()
    r.close()
    assert not list((store.data_dir / "tmp").glob("export-*"))                      # deleted after sending


def test_team_managers(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    owner = store.user_by_name("manuel").id
    tid = store.create_team(owner, "Squad")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter"}])
    mate = store.create_user("lia", "pw-lia-123456")
    c.post(f"/teams/{tid}/access", data={"add": str(mate)})
    assert store.team_role(tid, mate) == "member" and store.team_role(tid, owner) == "owner" and store.team_role(tid, 999) is None
    m = app.test_client()
    r = m.post("/login", data={"username": "lia", "password": "pw-lia-123456"})
    assert r.status_code == 302
    assert m.get(f"/teams/{tid}/settings").status_code == 403
    page = c.get(f"/teams/{tid}/settings").data.decode()
    assert "Can manage" in page and 'id="access"' in page
    c.post(f"/teams/{tid}/access", data={"uid": str(mate), "role": "manager"})
    assert store.team_role(tid, mate) == "manager"
    page = m.get(f"/teams/{tid}/settings").data.decode()
    assert "You manage this team for its owner" in page and 'id="access"' not in page
    assert m.post(f"/teams/{tid}/access", data={"uid": str(mate), "role": "member"}).status_code == 403
    assert m.post(f"/teams/{tid}/delete").status_code == 403 and store.team(tid) is not None
    assert c.post(f"/teams/{tid}/access", data={"uid": str(mate), "role": "boss"}).status_code == 400
    assert store.set_team_role(tid, mate, "member") and store.team_roles(tid) == {mate: "member"}
    _ = ADMIN_PW


def test_cache_cleanup(tmp_path):
    now = time.time()
    f = tmp_path / "cache" / "matches" / "a.json"
    f.parent.mkdir(parents=True)
    f.write_text("{}")
    os.utime(f, (now - 90 * 86400,) * 2)
    rows = {r["kind"]: r for r in wah.preview(tmp_path, 60, now)}
    assert rows["cache"]["files"] == 1
    assert wah.clean(tmp_path, ["cache"], 60, now)[0] == 1 and not f.exists()
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 2, 0)


def test_backup_leaves_out_what_can_be_made_again(app):  # noqa: F811 (fixture)
    """5.109: the game's exported files and the 3D maps built from them stay out (they can be exported again,
    and the game's files must never leave the server); the replay data and reports stay in."""
    setup_admin(app)
    store = app.extensions["nexus"]["store"]
    d = store.data_dir
    for rel in ("game/Ascent/map.usdc", "maps3d/Ascent.bin", "replays/m1.json.gz", "replays/m1.vrf",
                "reports/j1/report.html", "companion/2/rec.mp4", "companion/2/meta.json"):
        f = d / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x" * 100)
    res = bk.run(store)
    with tarfile.open(bk.backup_dir(store) / res["file"], "r:gz") as tar:
        names = set(tar.getnames())
    assert {"replays/m1.json.gz", "reports/j1/report.html", "companion/2/meta.json", "nexus.db"} <= names
    assert not any(n.startswith(("game", "maps3d")) or n.endswith((".vrf", ".mp4")) for n in names)
