"""5.78: the shorter team menu, the post toggles in one place, folding match screen cards, the throttled life tick."""
from helpers import add_profile, setup_admin


def test_menu_posts_fold(app, monkeypatch):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, maps=["Bind"])
    page = a.get(f"/teams/{tid}").data.decode()
    assert 'class="tm-more"' in page and "Find a sub" in page and "Clip of the week" in page
    s = a.get(f"/teams/{tid}/settings").data.decode()
    assert 'name="post_clip"' in s and 'name="post_life"' in s
    a.post(f"/teams/{tid}/discord", data={"post_clip": "1"})
    sy = store.team(tid).sync_info
    assert sy.get("posts_off") == ["life", "results", "digest", "pb", "poll"] and sy["life_off"] is True
    assert "nx-ms-fold" in a.get(f"/teams/{tid}/match?map=Bind").data.decode()
    tick = app.extensions["nexus"]["life_tick"]
    tick(force=True)
    assert tick() == []                                      # not again within 30 minutes
