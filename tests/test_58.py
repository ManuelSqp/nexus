"""5.8: the security log (Users › Security) and "Admins need two-factor login"."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import ADMIN_PW, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.web import totp, twofactor  # noqa: E402


def kinds(store, **kw):
    return [e["kind"] for e in store.events(100, **kw)]


def test_store_events(app):  # noqa: F811 (fixture)
    store = app.extensions["nexus"]["store"]
    store.add_event("login", 1, "manuel", "1.2.3.4", "password")
    store.add_event("login_failed", None, "x" * 100, "5.6.7.8", "no such user")
    ev = store.events(10)
    assert [e["kind"] for e in ev] == ["login_failed", "login"] and len(ev[0]["username"]) == 64
    assert [e["kind"] for e in store.events(10, ["login"])] == ["login"]
    assert [e["kind"] for e in store.events(10, user_id=1)] == ["login"]
    assert store.events(10, since="2999-01-01") == []


def test_log_and_page(app):  # noqa: F811 (fixture)
    twofactor._fails.clear()
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    anon = app.test_client()
    for _ in range(5):
        anon.post("/login", data={"username": "manuel", "password": "wrong-wrong"},
                  headers={"X-Forwarded-For": "9.9.9.9"})
    ks = kinds(store)
    assert ks.count("login_failed") == 5 and "lockout" in ks and "account_created" in ks
    anon.post("/login", data={"username": "ghost", "password": "wrong-wrong"})
    assert store.events(1)[0]["detail"] == "no such user" and store.events(1)[0]["user_id"] is None
    c.post("/admin/users", data={"username": "teammate", "password": "teammate-pw-1"})
    uid = store.user_by_name("teammate").id
    c.post(f"/admin/users/{uid}", data={"is_admin": "1", "new_password": "teammate-pw-2"})
    assert {"admin_changed", "password_changed"} <= set(kinds(store, user_id=uid))
    c.post(f"/admin/users/{uid}/reset-link")
    assert "reset_link" in kinds(store, user_id=uid)
    app.test_client().post("/login", data={"username": "teammate", "password": "teammate-pw-2"})
    assert store.events(1, user_id=uid)[0]["kind"] == "login" and store.events(1, user_id=uid)[0]["detail"] == "password"
    page = c.get("/admin/security").data.decode()
    assert "Wrong password" in page and "Locked for 10 minutes" in page and "Admins need two-factor login" in page
    assert "Security log" in c.get("/admin/users").data.decode()
    only = c.get(f"/admin/security?show=bad&user={uid}").data.decode()
    assert "Wrong password" not in only                                   # teammate had no failures
    assert app.test_client().get("/admin/security").status_code == 302
    other = app.test_client()
    store.update_user(uid, is_admin=0)
    other.post("/login", data={"username": "teammate", "password": "teammate-pw-2"})
    assert other.get("/admin/security").status_code == 403


def test_admins_need_two_factor(app):  # noqa: F811 (fixture)
    twofactor._fails.clear()
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel").id
    # can't switch it on without having it yourself
    c.post("/admin/security", data={"require_2fa_admins": "1"})
    assert store.get("require_2fa_admins") != "1"
    c.get("/account/two-factor")
    with c.session_transaction() as s:
        secret = s["tf_new"]
    c.post("/account/two-factor", data={"action": "on", "code": totp.code_at(secret, totp.now_step())})
    assert store.user(me).two_factor and "2fa_on" in kinds(store, user_id=me)
    c.post("/admin/security", data={"require_2fa_admins": "1"})
    assert store.get("require_2fa_admins") == "1"
    # another admin without it: only the setup page
    c.post("/admin/users", data={"username": "second", "password": "second-pw-123", "is_admin": "1"})
    sid = store.user_by_name("second").id
    b = app.test_client()
    b.post("/login", data={"username": "second", "password": "second-pw-123"})
    r = b.get("/account")
    assert r.status_code == 302 and r.headers["Location"].endswith("/account/two-factor")
    assert b.get("/account/two-factor").status_code == 200
    assert b.post("/logout").status_code == 302
    b.post("/login", data={"username": "second", "password": "second-pw-123"})
    r = app.test_client().post("/api/companion/login", json={"username": "second", "password": "second-pw-123"})
    assert r.status_code == 403
    # a normal user isn't affected
    c.post("/admin/users", data={"username": "player", "password": "player-pw-123"})
    p = app.test_client()
    p.post("/login", data={"username": "player", "password": "player-pw-123"})
    assert p.get("/account").status_code == 200
    # an admin with it can't turn his own off while it's required; another admin can
    r = c.post("/account/two-factor/change", data={"action": "off", "password": ADMIN_PW, "code": "000000"},
               follow_redirects=True)
    assert "so you can&#39;t turn it off" in r.data.decode() and store.user(me).two_factor
    store.set_two_factor(sid, totp.new_secret())
    c.post(f"/admin/users/{sid}/two-factor-off")
    ev = store.events(1, ["2fa_off"])[0]
    assert ev["user_id"] == sid and "by manuel" in ev["detail"]
