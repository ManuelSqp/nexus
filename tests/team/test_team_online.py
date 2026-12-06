"""5.46: who of the team is online on every team page (the people the team is shared with, and who they play as), and
"Review now?": a notification to the ones online (not you) and a message on the team's Discord; at most every 5 minutes."""
import json
from pathlib import Path

from helpers import add_profile, make_user, setup_admin

ROOT = Path(__file__).parents[2]


def test_team_online_and_review_now(app, monkeypatch):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    b = make_user(app, a, "mate")
    make_user(app, a, "stranger")
    mate = store.user_by_name("mate")
    pa, pb = add_profile(a, "adv1ce", "#LFT"), add_profile(a, "Mate", "#EU1")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter", "user_id": me.id}, {"pid": pb, "kind": "starter", "user_id": mate.id}],
                      discord={"focus_url": "https://discord.com/api/webhooks/1/abc"})
    store.add_team_access(tid, mate.id)
    b.get("/account")
    a.get("/account")
    d = a.get(f"/api/teams/{tid}/online").get_json()
    assert [(p["name"], p["online"], p["you"]) for p in d["people"]] == [("manuel", True, True), ("mate", True, False)]
    assert d["people"][1]["plays"] == "Mate" and d["people"][0]["plays"] == "adv1ce"
    from helpers import login
    s = login(app, "stranger", "user-pass-123")
    assert s.get(f"/api/teams/{tid}/online").status_code == 404
    # hidden: counts as offline for the others
    b.post("/account", data={"display_name": "", "email": ""})
    assert [p["online"] for p in a.get(f"/api/teams/{tid}/online").get_json()["people"] if p["name"] == "mate"] == [False]
    b.post("/account", data={"display_name": "", "email": "", "show_online": "1"})
    # Review now?
    posted = []
    monkeypatch.setattr("nexus.discord.post", lambda url, content="", *x, **k: posted.append((url, content)))
    r = a.post(f"/api/teams/{tid}/review-now", json={})
    assert r.status_code == 200 and r.get_json() == {"sent": 1, "discord": True}
    assert any(x["title"] == "Review now?" for x in store.inbox(mate.id)) and not any(x["title"] == "Review now?" for x in store.inbox(me.id))
    assert "**manuel** wants to review together now" in posted[0][1] and "/review-evening" in posted[0][1]
    assert a.post(f"/api/teams/{tid}/review-now", json={}).status_code == 429          # once every 5 minutes
    # the team pages have the strip
    assert f'id="team-online" data-tid="{tid}"' in a.get(f"/teams/{tid}/notes").data.decode()


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Review now?", "{x} wants to review together: {y}", "Someone just asked: wait a few minutes before asking again."):
        assert k in de and "ß" not in de[k], k
    js = (ROOT / "nexus/web/static/ui.js").read_text()
    assert "/api/teams/${tid}/online" in js and "/review-now" in js
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 46, 0)
    assert "## 5.46.0" in (ROOT / "CHANGELOG.md").read_text()
