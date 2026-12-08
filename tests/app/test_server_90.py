"""5.90: one player or team back from a backup, the status page to share."""
from helpers import add_profile, setup_admin

from nexus import docstore
from nexus.web import backup as bk


def test_restore_one_player(app):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pa, pb = add_profile(c, "adv1ce", "#LFT"), add_profile(c, "Mate", "#EU1")
    sr = app.extensions["nexus"]["stats"]
    fa = sr.games(pa).path.parent / "trainer.json"
    fb = sr.games(pb).path.parent / "trainer.json"
    docstore.write(fa, {"runs": [{"s": "grid", "score": 99}]})
    docstore.write(fb, {"runs": [{"s": "grid", "score": 11}]})
    name = bk.run(store)["file"]
    docstore.write(fa, {"runs": []})                    # the scores are gone
    docstore.write(fb, {"runs": [{"s": "grid", "score": 12}]})
    r = c.post("/settings/restore-part", data={"name": name, "what": f"player:{pa}"})
    assert r.status_code == 302
    assert docstore.read(fa, {})["runs"][0]["score"] == 99          # back
    assert docstore.read(fb, {})["runs"][0]["score"] == 12          # the other one untouched
    assert len(bk.list_backups(store)) >= 2                          # the undo point
    assert not bk.restore_part(store, "../evil.tar.gz", "player", pa)["ok"]


def test_restore_one_team(app):
    setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, sync={"calls": {"items": [{"id": "a", "text": "Go"}], "hidden": []}})
    name = bk.run(store)["file"]
    store.update_team(tid, sync={})
    assert bk.restore_part(store, name, "team", tid)["ok"]
    assert store.team(tid).sync_info["calls"]["items"][0]["text"] == "Go"


def test_status_page(app):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    anon = app.test_client()
    assert anon.get("/status").status_code in (302, 404)
    assert "Website" in c.get("/status").data.decode()
    store.set("status_public", "1")
    page = anon.get("/status").data.decode()
    assert "Website" in page and "Backups" in page and "manuel" not in page
