"""5.61: link previews (Open Graph tags) on Nexus pages and the public ones, and alerts when a scouted team's
roster changes."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from helpers import add_profile, make_user, setup_admin
from test_discord_bot import _setup

from nexus import docstore
from nexus.stats import scouting
from nexus.web.linkpreview import card_text, into_html, og_meta


def _metas(html: str) -> dict:
    import re
    return {m.group(1): m.group(2) for m in re.finditer(r'<meta (?:property|name)="([^"]+)" content="([^"]*)"', html)}


def test_og_tags(app):
    c = setup_admin(app)
    m = _metas(app.test_client().get("/login").data.decode())
    assert m["og:site_name"] == "Nexus" and m["og:title"].startswith("Log in") and m["og:image"].endswith("apple-touch-icon.png")
    assert m["twitter:card"] == "summary" and "Valorant" in m["og:description"]
    with app.test_request_context("/x"):
        t = str(og_meta('A "quoted" <title>', "d & e"))
        assert "&#34;quoted&#34; &lt;title&gt;" in t and "d &amp; e" in t and 'og:url" content="http://localhost/x"' in t
    p = SimpleNamespace(name="adv1ce", tag="LFT")
    assert card_text(p, {"games": 0}) == "adv1ce#LFT on Nexus: no games yet."
    assert card_text(p, {"games": 60, "wins": 31, "agent": "Jett", "kd": 1.12, "acs": 231.4}) == "Jett main · 1.12 K/D · 231 ACS · 31 of 60 won"
    h = into_html("<html><head><title>x</title></head><body></body></html>", "Report", "Shared")
    assert h.index('og:title" content="Report"') < h.index("</head>")
    assert into_html("<p>no head</p>", "a", "b") == "<p>no head</p>"
    assert c is not None


def test_public_pages_have_previews(app, monkeypatch):
    c = setup_admin(app)
    store, tid, pids, _sent = _setup(app, c, monkeypatch)
    pid = pids[0]
    c.post(f"/profiles/{pid}/card")
    tok = docstore.read(app.extensions["nexus"]["stats"].games(pid).path.parent / "card.json")["token"]
    m = _metas(app.test_client().get(f"/c/{tok}").data.decode())
    assert m["og:title"] == f"{store.profile(pid).name}#{store.profile(pid).tag} · player card" and " of " in m["og:description"]
    uid = store.user_by_name("manuel").id
    sid = store.create_strat(tid, uid, "Lotus", "attack", "A split", {"steps": [{"name": "Go", "call": "Fast A"}]})
    c.post(f"/teams/{tid}/share", data={"kind": "strat", "ref": str(sid)})
    from nexus.web.sharelinks import links
    tok = links(store, tid)[0]["token"]
    m = _metas(app.test_client().get(f"/s/{tok}").data.decode())
    assert m["og:title"].startswith("A split") and "Lotus · attack" in m["og:description"]


def _match(when: datetime, puuids: list[str]):
    players = [SimpleNamespace(puuid=p, name=p.upper(), tag="T") for p in puuids]
    return SimpleNamespace(started_at=when.isoformat(), players_on=lambda team: players)


def test_roster_changes():
    now = datetime(2026, 12, 7, tzinfo=timezone.utc)
    core = ["a", "b", "c", "d", "e"]
    old = scouting.roster([(_match(now - timedelta(days=d), core), "Red") for d in range(10, 15)])
    assert old["players"]["a"]["games"] == 5 and len(old["recent"]) == 3
    # e left, f joined in their newest match (and the 2 before had e still? no: f in all 3 newest)
    new = scouting.roster([(_match(now - timedelta(days=d), core[:4] + ["f"]), "Red") for d in range(0, 3)])
    ch = scouting.roster_changes(old, new, "2026-12-07")
    assert {(x["kind"], x["name"]) for x in ch} == {("joined", "F"), ("left", "E")}
    assert scouting.roster_changes(None, new) == [] and scouting.roster_changes(old, old) == []
    # only one new match: too soon to say someone left
    one = scouting.roster([(_match(now, core[:4] + ["f"]), "Red")])
    assert [x["kind"] for x in scouting.roster_changes(old, one)] == ["joined"]


def test_roster_alert(app):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pid = add_profile(c)
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter"}])
    make_user(app, c, "mate")
    store.add_team_access(tid, store.user_by_name("mate").id)
    pj = app.extensions["nexus"]["premier"]
    sent = pj.roster_alert(tid, {"id": "team-9", "name": "Rivals"}, [{"kind": "joined", "name": "Zed", "tag": "1", "at": "2026-12-07"},
                                                                     {"kind": "left", "name": "Old", "tag": "2", "at": "2026-12-07"}])
    assert set(sent) == {me.id, store.user_by_name("mate").id}
    box = store.inbox(me.id)[0]
    assert box["title"] == "Rivals: roster change" and box["body"] == "Zed joined; Old left" and box["kind"] == "roster"
    assert "Opponent rosters" in c.get("/account").data.decode()
