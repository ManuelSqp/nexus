"""5.83: the result card (your team only) and the weekly digest."""
from datetime import datetime
from types import SimpleNamespace as NS

from nexus.stats import postmatch as pm


def test_card_only_us():
    p = lambda name, team, score: NS(name=name, agent="Jett", kills=20, deaths=10, assists=3, score=score, team=team)   # noqa: E731
    ps = [p("Ours", "Red", 4000), p("Theirs", "Blue", 9000)]
    m = NS(map_name="Bind", queue="custom", rounds=[NS(kills=[], plant=None, winning_team="Red", side_of=lambda t: "attack")] * 13,
           players_on=lambda t: [x for x in ps if x.team == t])
    c = pm.card(m, "Red", {"first_death": 40}, "custom")
    assert c["title"] == "WIN 13–0 on Bind · custom" and "Ours" in c["description"] and "Theirs" not in c["description"]


def test_digest_tick(app, monkeypatch):
    from helpers import add_profile, setup_admin
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter"}], discord={"prep_url": "https://discord.com/api/webhooks/1/x"},
                      sync={"duties": ["Book scrims"]})
    sent = []
    monkeypatch.setattr("nexus.discord.post", lambda url, text="", **kw: sent.append(text))
    tick = app.extensions["nexus"]["digest_tick"]
    assert tick(datetime(2026, 12, 8, 12)) == []                     # a Tuesday
    assert tick(datetime(2026, 12, 7, 12)) == [tid]
    assert "Peek: last week" in sent[0] and "Book scrims: adv1ce" in sent[0]
    assert tick(datetime(2026, 12, 7, 13)) == []                      # once a week
