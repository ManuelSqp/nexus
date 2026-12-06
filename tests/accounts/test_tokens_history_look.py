"""5.48: personal access tokens (read only, for your own scripts), the team's history (who changed strats, playbook,
roster or settings, and when) and the Auto look (follows the system's light or dark mode)."""
import json
from pathlib import Path

from helpers import add_profile, login, make_user, setup_admin

from nexus.web.store import roster_changes

ROOT = Path(__file__).parents[2]


def _bearer(t):
    return {"Authorization": f"Bearer {t}"}


def test_access_tokens(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pid = add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter", "user_id": me.id}])
    assert 'id="tokens"' in a.get("/account").data.decode()
    r = a.post("/account/tokens", data={"name": "Home Assistant"})
    page = r.data.decode()
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store" and "/api/v1/me" in page
    tok = page.split('id="tok" value="', 1)[1].split('"', 1)[0]
    assert tok.startswith("nx_") and store.api_tokens(me.id)[0]["name"] == "Home Assistant"
    assert "session_key" not in store.api_tokens(me.id)[0]
    assert any(e["kind"] == "api_token_added" for e in store.events(limit=20))
    # what a script sees (no browser session)
    s = app.test_client()
    assert s.get("/api/v1/me").status_code == 401
    assert s.get("/api/v1/me", headers=_bearer("nx_wrong")).status_code == 401
    d = s.get("/api/v1/me", headers=_bearer(tok)).get_json()
    assert d["user"] == "manuel" and d["players"][0]["id"] == pid and d["teams"] == [{"id": tid, "name": "Peek"}]
    assert s.get(f"/api/v1/players/{pid}/report", headers=_bearer(tok)).get_json() == {"player": "adv1ce", "report": None}
    aim = s.get(f"/api/v1/players/{pid}/aim", headers=_bearer(tok)).get_json()
    assert aim["player"] == "adv1ce" and aim["week"] == {"sessions": 0, "reps": 0} and aim["url"].endswith(f"/profiles/{pid}/aim/maps")
    nm = s.get(f"/api/v1/teams/{tid}/next-match", headers=_bearer(tok))
    assert nm.status_code == 200 and nm.get_json()["team"] == "Peek"
    # read only, and only your own things
    assert s.post("/api/v1/me", headers=_bearer(tok)).status_code == 405
    assert s.get("/account", headers=_bearer(tok)).status_code == 302          # the token isn't a login
    other = make_user(app, a, "other")
    po = add_profile(other, "Else", "#EU1")
    assert s.get(f"/api/v1/players/{po}/report", headers=_bearer(tok)).status_code == 404
    assert s.get(f"/api/v1/players/{po}/report", headers=_bearer(tok)).get_json() == {"error": "Not found."}
    # a new password stops it; deleting removes it
    store.set_password(me.id, "a-new-password-123")
    assert s.get("/api/v1/me", headers=_bearer(tok)).status_code == 401
    assert store.api_tokens(me.id)[0]["valid"] is False
    a = login(app, "manuel", "a-new-password-123")
    tok2 = a.post("/account/tokens", data={"name": "Overlay"}).data.decode().split('id="tok" value="', 1)[1].split('"', 1)[0]
    assert s.get("/api/v1/me", headers=_bearer(tok2)).status_code == 200
    tid2 = next(t["id"] for t in store.api_tokens(me.id) if t["name"] == "Overlay")
    a.post(f"/account/tokens/{tid2}/delete")
    assert s.get("/api/v1/me", headers=_bearer(tok2)).status_code == 401
    for i in range(store.API_TOKENS_MAX):
        store.add_api_token(me.id, f"t{i}")
    assert store.add_api_token(me.id, "one too many") is None


def test_roster_changes():
    class P:
        def __init__(self, n):
            self.name = n
    names = {1: P("A"), 2: P("B"), 3: P("C")}
    old = [{"pid": 1, "kind": "starter"}, {"pid": 2, "kind": "starter"}, {"pid": 4, "kind": "removed"}]
    new = [{"pid": 1, "kind": "sub"}, {"pid": 3, "kind": "starter"}]
    assert sorted(roster_changes(old, new, names.get)) == [("Joined the roster", "C"), ("Left the roster", "B"), ("Now a sub", "A")]
    assert roster_changes(old, old, names.get) == []


def test_team_history(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa, pb = add_profile(a, "adv1ce", "#LFT"), add_profile(a, "Mate", "#EU1")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter"}])          # no one logged in: "automatic"
    store.update_team(tid, members=[{"pid": pa, "kind": "starter"}, {"pid": pb, "kind": "sub"}])
    rows = store.team_log(tid)
    assert [(r["what"], r["detail"], r["who"]) for r in rows] == [("Joined the roster", "Mate", None), ("Joined the roster", "adv1ce", None)]
    # through the site: who did it
    r = a.post(f"/teams/{tid}/playbook", data={"playbook": ""})
    assert r.status_code == 302
    a.post(f"/teams/{tid}/playbook", data={"playbook": ""})                   # again within minutes: one line, twice
    top = store.team_log(tid)[0]
    assert (top["kind"], top["what"], top["who"], top["n"]) == ("playbook", "Playbook changed", "manuel", 2)
    a.post(f"/teams/{tid}/strats", data={"map": "Ascent", "side": "attack", "name": "A split"})
    top = store.team_log(tid)[0]
    assert (top["what"], top["detail"]) == ("New strat", "A split · Ascent · attack")
    sid = store.strats(tid)[0]["id"]
    a.post(f"/teams/{tid}/strats/{sid}/delete")
    assert (store.team_log(tid)[0]["what"], store.team_log(tid)[0]["detail"]) == ("Strat deleted", "A split · Ascent · attack")
    n = len(store.team_log(tid))
    a.post(f"/teams/{tid}/strats", data={"map": "Nowhere", "side": "attack"})   # refused: no line
    assert len(store.team_log(tid)) == n
    page = a.get(f"/teams/{tid}/history").data.decode()
    assert 'id="team-history"' in page and "Strat deleted" in page and "automatic" in page and "(2×)" in page
    assert "Joined the roster" not in a.get(f"/teams/{tid}/history?kind=strats").data.decode()
    assert f'/teams/{tid}/history"' in a.get(f"/teams/{tid}/settings").data.decode()
    s = make_user(app, a, "stranger")
    assert s.get(f"/teams/{tid}/history").status_code == 404
    for i in range(store.TEAM_LOG_KEEP + 5):
        store.add_team_log(tid, None, "settings", f"x{i}")
    assert len(store.team_log(tid, limit=10000)) == store.TEAM_LOG_KEEP


def test_auto_look():
    base = (ROOT / "nexus/web/templates/base.html").read_text()
    for x in ("if(t==='auto'){r.dataset.look='auto';r.dataset.theme=sys();}",
              "q.addEventListener('change',()=>{if(r.dataset.look==='auto')r.dataset.theme=sys();});",
              "n = {dark: 'light', light: 'auto', auto: 'dark'}[look()];",
              "auto: 'Like your system (click: dark)'"):
        assert x in base, x
    assert "#themebtn.auto::after" in (ROOT / "nexus/web/static/app.css").read_text()


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Access tokens", "Make a token", "Your new access token", "History", "Strat deleted", "Joined the roster",
              "Dark (click: light)", "Light (click: like your system)", "Like your system (click: dark)", "automatic"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 48, 0)
    assert "## 5.48.0" in (ROOT / "CHANGELOG.md").read_text()
