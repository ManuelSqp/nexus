"""5.83: the result card (your team only) and the weekly digest."""
from datetime import datetime

from nexus.stats import postmatch as pm


def test_card_only_us(synthetic):
    from nexus.pipeline import load_match_from_file
    m = load_match_from_file(synthetic["match"])
    me = m.find_player("adv1ce", "LFT")
    c = pm.card(m, me.team, {"first_death": 40}, "custom")
    ours = {p.name for p in m.players_on(me.team)}
    theirs = {p.name for p in m.players.values() if p.team != me.team}
    d = c["description"]
    assert c["title"].endswith(f"on {m.map_name} · custom") and all(n[:13] in d for n in ours)
    assert not any(n in d for n in theirs - ours)                       # nothing about the other team
    assert ("**MVP:**" in d or "**Team MVP:**" in d) and "```" in d and "Place" in d    # 5.111: the scoreboard
    board = pm.scoreboard(m, me.team)
    assert len(board) == len(ours) and board == sorted(board, key=lambda x: (x["place"], -x["acs"]))
    assert all(0 <= x["rating"] <= 1000 for x in board if x["rating"] != "–")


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
