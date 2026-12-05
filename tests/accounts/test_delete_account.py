"""5.24: delete your own Nexus account (Account › Delete my account): typed username, password (and a code with
two-factor login); everything that's only yours goes, the replay files stay; teams other people use can be given to
one of them; refused for the last admin and while a report is being made."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, make_user, setup_admin  # noqa: E402

from nexus import docstore  # noqa: E402
from nexus.web import totp, twofactor  # noqa: E402

ROOT = Path(__file__).parents[2]
PW = "user-pass-123"


@pytest.fixture(autouse=True)
def _no_old_fails(monkeypatch):
    monkeypatch.setattr(twofactor, "_fails", {})


def _store(app):
    return app.extensions["nexus"]["store"]


def _user(app, admin, name="burn"):
    c = make_user(app, admin, name)
    return c, _store(app).user_by_name(name)


def test_needs_the_username_and_the_password(app):  # noqa: F811
    admin = setup_admin(app)
    c, u = _user(app, admin)
    pid = add_profile(c, "burn", "#EU1")
    store = _store(app)
    page = c.get("/account/delete").data.decode()
    assert "What's deleted" in page and "The replay files" in page and 'name="confirm"' in page and "burn#EU1" in page
    assert 'name="code"' not in page                                       # no two-factor: no code
    assert 'href="/account/delete"' in c.get("/account").data.decode()
    r = c.post("/account/delete", data={"confirm": "Burn", "password": PW})     # not exactly the username
    assert r.status_code == 302 and store.user(u.id) is not None
    assert "Type your username exactly" in c.get("/account/delete").data.decode()
    c.post("/account/delete", data={"confirm": "burn", "password": "wrong"})
    assert store.user(u.id) is not None and "Your password is wrong." in c.get("/account/delete").data.decode()
    kinds = [e["kind"] for e in store.events(user_id=u.id)]
    assert kinds.count("delete_failed") == 2
    r = c.post("/account/delete", data={"confirm": "burn", "password": PW})
    assert r.status_code == 302 and r.headers["Location"].endswith("/login")
    assert store.user(u.id) is None and store.profile(pid) is None and not store.profile_dir(pid).exists()
    assert c.get("/account").status_code == 302                            # logged out
    r = app.test_client().post("/login", data={"username": "burn", "password": PW})
    assert r.status_code != 302 and b"Wrong username or password." in r.data   # the login is gone
    assert any(e["kind"] == "account_deleted" for e in store.events(user_id=u.id))   # the security log keeps it


def test_everything_yours_goes_the_replays_stay(app):  # noqa: F811
    admin = setup_admin(app)
    store = _store(app)
    other = add_profile(admin, "other", "#EU2")                            # someone else's player
    c, u = _user(app, admin)
    pid = add_profile(c, "burn", "#EU1")
    data = Path(store.data_dir)
    files = [store.upload_dir(u.id) / "vod.mp4", data / "companion" / str(u.id) / "clip.mp4",
             data / "aim" / f"keys-{u.id}.json", store.profile_dir(other) / "stats" / f"ask-u{u.id}.json",
             store.profile_dir(pid) / "stats" / "games.json"]
    for f in files:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x")
    docstore.write(data / "aim" / f"user-{u.id}.json", {"mine": 1})
    docstore.write(data / "sandbox" / f"user-{u.id}.json", {"mine": 1})
    docstore.write(store.profile_dir(pid) / "stats" / "trainer.json", {"mine": 1})
    keep = [data / "replays" / "0123abcd.vrf", data / "aim" / f"keys-{admin_id(store)}.json"]
    for f in keep:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x")
    store._exec("INSERT INTO passkeys(user_id, cred_id, public_key, created) VALUES(?, 'c1', x'00', '2026')", (u.id,))
    store.add_token("reset", 3600, user_id=u.id)
    store.set(f"seen_version:{u.id}", "5.23.3")
    c.post("/account/delete", data={"confirm": "burn", "password": PW})
    assert store.user(u.id) is None
    for f in files:
        assert not f.exists(), f
    for f in (data / "aim" / f"user-{u.id}.json", data / "sandbox" / f"user-{u.id}.json",
              store.profile_dir(pid) / "stats" / "trainer.json"):
        assert docstore.read(f, None) is None, f
    for f in keep:
        assert f.exists(), f
    assert store.profile(other) is not None
    assert not store._all("SELECT 1 FROM passkeys WHERE user_id = ?", (u.id,))
    assert not store._all("SELECT 1 FROM tokens WHERE user_id = ?", (u.id,))
    assert store.get(f"seen_version:{u.id}") in (None, "")


def admin_id(store):
    return store.user_by_name("manuel").id


def test_teams_given_away_or_deleted(app):  # noqa: F811
    admin = setup_admin(app)
    store = _store(app)
    c, u = _user(app, admin)
    _b, bob = _user(app, admin, "bob")
    p1 = add_profile(c, "burn", "#EU1")
    p2 = add_profile(c, "mate", "#EU2")
    bobs_mate = store.create_profile(bob.id, "mate", "#EU2")                 # bob has that player already
    given = store.create_team(u.id, "Given")
    store.update_team(given, members=[{"pid": p1, "kind": "starter"}, {"pid": p2, "kind": "starter", "user_id": bob.id}])
    store.add_team_access(given, bob.id)
    gone = store.create_team(u.id, "Gone")
    store.update_team(gone, members=[{"pid": p1, "kind": "starter"}])
    store.add_team_access(gone, bob.id)
    alone = store.create_team(u.id, "Alone")
    bobs = store.create_team(bob.id, "Bobs")                                  # burn plays in bob's team
    store.update_team(bobs, members=[{"pid": bobs_mate, "kind": "starter", "user_id": u.id}])
    store.add_team_access(bobs, u.id)
    tdir = Path(store.data_dir) / "teams"
    for t in (given, gone, alone):
        (tdir / str(t)).mkdir(parents=True, exist_ok=True)
        (tdir / str(t) / "plan.json").write_text("{}")
    page = c.get("/account/delete").data.decode()
    assert f'name="give_{given}"' in page and f'name="give_{gone}"' in page and f'name="give_{alone}"' not in page
    assert f'<option value="{bob.id}" selected>Give it to bob</option>' in page and "Delete it with my account" in page
    c.post("/account/delete", data={"confirm": "burn", "password": PW, f"give_{given}": str(bob.id), f"give_{gone}": "delete"})
    assert store.user(u.id) is None
    t = store.team(given)
    assert t.owner_id == bob.id and not store.has_team_access(given, bob.id)
    pids = [m["pid"] for m in t.member_list]
    assert pids == [p1, bobs_mate]                       # burn's player moved to bob, bob's own "mate" used for his
    assert store.profile(p1).owner_id == bob.id and store.profile(p2) is None
    assert (tdir / str(given) / "plan.json").exists()
    assert store.team(gone) is None and store.team(alone) is None
    assert not (tdir / str(gone)).exists() and not (tdir / str(alone)).exists()
    assert "user_id" not in store.team(bobs).member_list[0]                 # nobody "plays as" a deleted account


def test_not_the_last_admin_not_while_a_report_runs(app):  # noqa: F811
    admin = setup_admin(app)
    store = _store(app)
    me = store.user_by_name("manuel")
    page = admin.get("/account/delete").data.decode()
    assert "You&#39;re the only admin" in page and 'name="confirm"' not in page
    admin.post("/account/delete", data={"confirm": "manuel", "password": "admin-pass-123"})
    assert store.user(me.id) is not None
    c, u = _user(app, admin)
    pid = add_profile(c, "burn", "#EU1")
    store.create_job("j1", pid, "m1", "stats")
    store._exec("UPDATE jobs SET status = 'running' WHERE id = 'j1'")
    assert "A report of yours is being made right now" in c.get("/account/delete").data.decode()
    c.post("/account/delete", data={"confirm": "burn", "password": PW})
    assert store.user(u.id) is not None


def test_two_factor_needs_a_code(app):  # noqa: F811
    admin = setup_admin(app)
    store = _store(app)
    c, u = _user(app, admin)
    secret = totp.new_secret()
    store._exec("UPDATE users SET totp_secret = ? WHERE id = ?", (secret, u.id))   # on, without logging him out
    assert 'name="code"' in c.get("/account/delete").data.decode()
    c.post("/account/delete", data={"confirm": "burn", "password": PW, "code": "000000"})
    assert store.user(u.id) is not None and "That code didn&#39;t work." in c.get("/account/delete").data.decode()
    code = totp.code_at(secret, totp.now_step())
    c.post("/account/delete", data={"confirm": "burn", "password": PW, "code": code})
    assert store.user(u.id) is None


def test_admins_delete_the_same_way(app):  # noqa: F811
    admin = setup_admin(app)
    store = _store(app)
    c, u = _user(app, admin)
    clip = Path(store.data_dir) / "companion" / str(u.id) / "clip.mp4"
    clip.parent.mkdir(parents=True, exist_ok=True)
    clip.write_text("x")
    admin.post(f"/admin/users/{u.id}/delete")
    assert store.user(u.id) is None and not clip.exists()


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Delete my account", "What's deleted", "What stays", "Delete my account for good", "Give it to {x}",
              "Delete it with my account", "Your password is wrong.", "Type your username exactly as shown to confirm.",
              "Your account and its data are deleted. Bye!",
              "You're the only admin. Make someone else admin first (Users), or this server would have none."):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 24, 0)
    assert "## 5.24.0" in (ROOT / "CHANGELOG.md").read_text()
