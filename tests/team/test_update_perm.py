"""5.120: an admin lets a user press Update now (the "update" permission)."""
from helpers import ADMIN_PW, setup_admin


def test_update_permission(app, monkeypatch):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    uid = store.create_user("friend", ADMIN_PW)
    b = app.test_client()
    b.post("/login", data={"username": "friend", "password": ADMIN_PW})
    assert b.get("/settings/update").status_code == 403 and b.get("/admin/overview").status_code == 403
    assert "Can press Update now" in a.get(f"/admin/users/{uid}").data.decode()
    a.post(f"/admin/users/{uid}", data={"perm_update": "1", "vod_dir": ""})
    u = store.user(uid)
    assert u.can("update") and u.can("overview") and not u.is_admin
    import nexus.self_update as core
    monkeypatch.setattr(core, "unit", lambda name: {})
    assert "Update now" in b.get("/admin/overview").data.decode()
    assert "Update Nexus" in b.get("/settings/update").data.decode()
    assert b.get("/settings").status_code == 403                     # the rest of Settings stays admin-only
    a.post(f"/admin/users/{uid}", data={"vod_dir": ""})              # taken away again
    assert not store.user(uid).can("update") and b.get("/settings/update").status_code == 403
