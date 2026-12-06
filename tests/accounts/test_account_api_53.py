"""5.53: answering from a notification, quiet hours, log out everywhere, access tokens for one player or team with a
rate limit and more to read (online, today, daily challenge), the export's new parts and the HenrikDev key check."""
import io
import json
import zipfile
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace as NS

from helpers import ADMIN_PW, add_profile, login, setup_admin

from nexus import henrik
from nexus.web import ops, push

ROOT = Path(__file__).parents[2]


def _bearer(t):
    return {"Authorization": f"Bearer {t}"}


def _token(a, name="T", scope=""):
    return a.post("/account/tokens", data={"name": name, "scope": scope}).data.decode().split('id="tok" value="', 1)[1].split('"', 1)[0]


def test_quiet_hours_and_actions(app, monkeypatch):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    u = NS(prefs=json.dumps({"quiet": {"from": "23:00", "to": "08:00"}}))
    assert push.quiet_hours(u) == ("23:00", "08:00")
    assert push.is_quiet(u, datetime(2026, 12, 6, 23, 30)) and push.is_quiet(u, datetime(2026, 12, 6, 7, 59))
    assert not push.is_quiet(u, datetime(2026, 12, 6, 8, 0)) and not push.is_quiet(u, datetime(2026, 12, 6, 12, 0))
    assert push.quiet_hours(NS(prefs='{"quiet": {"from": "9", "to": "x"}}')) is None
    assert push.is_quiet(NS(prefs=json.dumps({"quiet": {"from": "12:00", "to": "14:00"}})), datetime(2026, 1, 1, 13, 0))
    a.post("/account", data={"notify": "1", "n_reminder": "1", "quiet_from": "22:30", "quiet_to": "07:00"})
    assert json.loads(store.user(me.id).prefs)["quiet"] == {"from": "22:30", "to": "07:00"}
    assert 'value="22:30"' in a.get("/account").data.decode()
    a.post("/account", data={"notify": "1", "n_reminder": "1", "quiet_from": "", "quiet_to": ""})
    assert "quiet" not in json.loads(store.user(me.id).prefs)
    # the payload with buttons
    sent = []
    monkeypatch.setattr(push, "available", lambda: True)
    monkeypatch.setattr(push, "keys", lambda s: ("pub", "priv"))
    monkeypatch.setattr(push, "_send_one", lambda s, sub, payload, priv, claim: sent.append(payload) or True)
    monkeypatch.setattr(store, "push_subs", lambda uid: [{"endpoint": "e", "keys": "{}"}])
    n = push.send(store, me.id, "Match tonight?", "x", url="/teams/1", tag="r", kind="reminder", wait=True,
                  actions=[{"action": "yes", "title": "Yes"}, {"action": "maybe", "title": "Maybe"}, {"action": "no", "title": "No"}],
                  act={"url": "/api/teams/1/availability", "day": "2026-12-06", "ok": "Saved"})
    assert n == 1 and sent[0]["actions"][2] == {"action": "no", "title": "No"} and sent[0]["act"]["day"] == "2026-12-06"
    sw = a.get("/sw.js").data.decode()
    assert "e.action && act && act.url" in sw and "actions: (d.actions || []).slice(0, 3)" in sw
    # in quiet hours: only the bell
    store.update_user(me.id, prefs=json.dumps({"quiet": {"from": "00:00", "to": "23:59"}}))
    sent.clear()
    assert push.send(store, me.id, "x", "y", kind="reminder", wait=True) == 0 and not sent
    assert store.inbox(me.id)[0]["title"] == "x"
    rem = (ROOT / "nexus/web/reminders.py").read_text()
    assert 'act={"url": f"/api/teams/{t.id}/availability", "day": col["day"], "ok": "Saved"}' in rem


def test_logout_everywhere(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    other = login(app, "manuel", ADMIN_PW)
    tok = _token(a)
    s = app.test_client()
    assert s.get("/api/v1/me", headers=_bearer(tok)).status_code == 200
    r = a.post("/account/logout-everywhere")
    assert r.status_code == 302
    assert a.get("/account").status_code == 200                       # still in here
    assert other.get("/account").status_code == 302                   # the other session is out
    assert s.get("/api/v1/me", headers=_bearer(tok)).status_code == 401
    assert any(e["kind"] == "logout_everywhere" for e in store.events(limit=10))


def test_scoped_tokens_rate_and_reads(app, monkeypatch):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa, pb = add_profile(a, "adv1ce", "#LFT"), add_profile(a, "Solo", "#EU1")
    tid = store.create_team(me.id, "Peek")
    tid2 = store.create_team(me.id, "Other")
    store.update_team(tid, members=[{"pid": pa, "kind": "starter", "user_id": me.id}])
    s = app.test_client()
    tp = _token(a, "player", f"p:{pb}")
    assert store.api_tokens(me.id)[0]["scope"] == f"p:{pb}"
    d = s.get("/api/v1/me", headers=_bearer(tp)).get_json()
    assert d["scope"] == f"p:{pb}" and [p["id"] for p in d["players"]] == [pb] and d["teams"] == []
    assert s.get(f"/api/v1/players/{pb}/report", headers=_bearer(tp)).status_code == 200
    assert s.get(f"/api/v1/players/{pa}/report", headers=_bearer(tp)).status_code == 404
    assert s.get(f"/api/v1/teams/{tid}/online", headers=_bearer(tp)).status_code == 404
    tt = _token(a, "team", f"t:{tid}")
    d = s.get("/api/v1/me", headers=_bearer(tt)).get_json()
    assert [t["id"] for t in d["teams"]] == [tid] and [p["id"] for p in d["players"]] == [pa]
    assert s.get(f"/api/v1/players/{pa}/aim", headers=_bearer(tt)).status_code == 200
    assert s.get(f"/api/v1/teams/{tid2}/today", headers=_bearer(tt)).status_code == 404
    on = s.get(f"/api/v1/teams/{tid}/online", headers=_bearer(tt)).get_json()
    assert on["team"] == "Peek" and on["review"] is None and "people" in on
    td = s.get(f"/api/v1/teams/{tid}/today", headers=_bearer(tt)).get_json()
    assert td["team"] == "Peek" and isinstance(td["items"], list)
    assert s.get("/api/v1/daily", headers=_bearer(tt)).get_json() == {"daily": None}       # no 3D map here
    bad = _token(a, "bad", "t:99999")
    assert store.api_tokens(me.id)[0]["scope"] == ""                   # not yours: everything of yours instead
    assert "(Peek)" in a.get("/account").data.decode() and "(Solo)" in a.get("/account").data.decode()
    # the rate limit
    import nexus.web as nw
    monkeypatch.setattr(nw, "API_RATE", 3)
    nw._api_rate.clear()
    codes = [s.get("/api/v1/me", headers=_bearer(bad)).status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]


def test_export_and_henrik(app, monkeypatch):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pa = add_profile(a, "adv1ce", "#LFT")
    tid = store.create_team(me.id, "Peek")
    store.add_team_log(tid, me.id, "settings", "Team settings changed")
    _token(a, "HA")
    store.set("rchal:ABCDEF", json.dumps({"map": "Ascent", "seed": 3, "opts": {}, "by": "adv1ce", "by_pid": pa, "scores": []}))
    store.set("rchal:ZZZZZZ", json.dumps({"map": "Ascent", "seed": 3, "opts": {}, "by": "x", "by_pid": 99999, "scores": []}))
    z = zipfile.ZipFile(io.BytesIO(a.get("/account/export").data))
    names = z.namelist()
    assert any(n.endswith("/history.json") for n in names)
    tokens = json.loads(z.read("access-tokens.json"))
    assert tokens[0]["name"] == "HA" and "nx_" not in z.read("access-tokens.json").decode()
    assert list(json.loads(z.read("practice/range-challenges.json"))) == ["ABCDEF"]
    assert [k for k, _v in store.kv_like("rchal:")] == ["rchal:ABCDEF", "rchal:ZZZZZZ"]
    assert store.kv_like("rchal_") == []
    # HenrikDev
    store.set("henrik_api_key", "k")
    henrik.USAGE.clear()
    assert ops.henrik_check(store, 1000.0)[1] == "warn"
    henrik.USAGE.append((900.0, 200, "match"))
    assert ops.henrik_check(store, 1000.0)[1:3] == ("ok", "HenrikDev API key works (last answer 1 min ago)") or ops.henrik_check(store, 1000.0)[1] == "ok"
    henrik.USAGE.append((950.0, 401, "match"))
    assert ops.henrik_check(store, 1000.0)[1:3] == ("bad", "HenrikDev rejects the API key")

    class R:
        status_code = 200
        headers = {}

        def json(self):
            return {"data": {}}
    monkeypatch.setattr(henrik.requests.Session, "get", lambda self, url, **k: R())
    r = a.post("/admin/health/henrik-test")
    assert r.status_code == 302 and json.loads(store.get("henrik_test"))["ok"] is True
    assert ops.henrik_check(store, json.loads(store.get("henrik_test"))["at"] + 5)[1] == "ok"
    assert "Test the key" in a.get("/admin/health").data.decode()
    henrik.USAGE.clear()


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Log out everywhere", "Log out everywhere else", "Quiet from", "until", "Can read", "everything of yours",
              "Test the key", "HenrikDev rejects the API key", "Saved", "Maybe"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 53, 0)
    assert "## 5.53.0" in (ROOT / "CHANGELOG.md").read_text()
