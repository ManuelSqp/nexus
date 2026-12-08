"""5.89: personal bests in Discord, the weekly "who can play" ask."""
from datetime import datetime

from helpers import add_profile, setup_admin

from nexus.stats import trainer as tr


def _team(app, monkeypatch):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter"}], discord={"prep_url": "https://discord.com/api/webhooks/1/x"})
    sent = []
    monkeypatch.setattr("nexus.discord.post", lambda url, text="", **kw: sent.append(text))
    return a, store, tid, pa, sent


def test_personal_best(app, monkeypatch):
    a, store, tid, pa, sent = _team(app, monkeypatch)
    sc = next(k for k, v in tr.SCENARIOS.items() if v["kind"] == "click")
    run = lambda s: a.post(f"/profiles/{pa}/trainer/runs", json={"scenario": sc, "score": s, "seconds": 30, "hits": 5, "shots": 6})  # noqa: E731
    run(50)                     # the first score: no post
    run(40)                     # not a best
    run(60)
    assert len(sent) == 1 and "adv1ce" in sent[0] and "60" in sent[0] and "before: 50" in sent[0]
    info = store.team(tid).sync_info
    info["posts_off"] = ["pb"]
    store.update_team(tid, sync=info)
    run(70)
    assert len(sent) == 1


def test_weekly_ask(app, monkeypatch):
    a, store, tid, pa, sent = _team(app, monkeypatch)
    tick = app.extensions["nexus"]["poll_tick"]
    assert tick(datetime(2026, 12, 13, 12)) == []              # Sunday noon: not yet
    assert tick(datetime(2026, 12, 12, 19)) == []              # Saturday
    assert tick(datetime(2026, 12, 13, 19)) == [tid]
    assert tick(datetime(2026, 12, 13, 20)) == []              # once a week
