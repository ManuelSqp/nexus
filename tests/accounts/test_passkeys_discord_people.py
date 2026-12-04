"""5.14: passkeys, log in with Discord, the public player card, tryouts and the season recap."""
from types import SimpleNamespace

from helpers import ADMIN_PW, setup_admin
from test_discord_bot import _setup

from nexus.stats import recap


def test_passkeys(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    import webauthn
    assert "Add a passkey" in c.get("/account/passkeys").data.decode()
    assert "Passkeys and Discord" in c.get("/account").data.decode()
    opts = c.post("/account/passkeys/options").get_json()
    assert opts["rp"]["name"] == "Nexus" and opts["challenge"] and opts["authenticatorSelection"]["residentKey"] == "required"
    monkeypatch.setattr(webauthn, "verify_registration_response",
                        lambda **kw: SimpleNamespace(credential_id=b"cred-1", credential_public_key=b"pk", sign_count=0))
    assert c.post("/account/passkeys", json={"credential": {"id": "x"}, "name": "Gaming PC"}).get_json()["ok"]
    keys = app.extensions["nexus"]["passkeys_of"](store.user_by_name("manuel").id)
    assert [k["name"] for k in keys] == ["Gaming PC"]
    assert c.post("/account/passkeys", json={"credential": {}}).status_code == 400          # no challenge waiting
    anon = app.test_client()
    assert "Log in with a passkey" in anon.get("/login").data.decode()
    assert anon.post("/login/passkey", json={}).status_code == 400
    anon.post("/login/passkey/options")
    assert anon.post("/login/passkey", json={"credential": {"id": "nope"}}).status_code == 401
    anon.post("/login/passkey/options")
    monkeypatch.setattr(webauthn, "verify_authentication_response", lambda **kw: SimpleNamespace(new_sign_count=5))
    r = anon.post("/login/passkey", json={"credential": {"id": keys[0]["cred_id"]}})
    assert r.get_json()["ok"] and anon.get("/account").status_code == 200
    assert store.events(1, ["login"])[0]["detail"] == "passkey (Gaming PC)"
    c.post(f"/account/passkeys/{keys[0]['id']}/remove")
    assert app.extensions["nexus"]["passkeys_of"](store.user_by_name("manuel").id) == []


def test_discord_login(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    import nexus.web.discordlogin as dl
    assert c.get("/login/discord").status_code == 302                       # not set up: back to login
    store.set("discord_app_id", "555555555555555555")
    store.set("discord_client_secret", "s3cret")

    class R:
        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d
    monkeypatch.setattr(dl.requests, "post", lambda *a, **k: R({"access_token": "at"}))
    monkeypatch.setattr(dl.requests, "get", lambda *a, **k: R({"id": "123456789012345678", "username": "adv1ceo"}))
    r = c.get("/login/discord")
    assert r.status_code == 302 and r.headers["Location"].startswith(dl.AUTH) and "scope=identify" in r.headers["Location"]
    with c.session_transaction() as s:
        state = s["dl"]["s"]
    c.get(f"/login/discord/callback?state={state}&code=abc")
    assert store.user_by_name("manuel").discord_id == "123456789012345678"
    anon = app.test_client()
    assert "Log in with Discord" in anon.get("/login").data.decode()
    anon.get("/login/discord")
    with anon.session_transaction() as s:
        state = s["dl"]["s"]
    assert anon.get("/login/discord/callback?state=wrong&code=abc").status_code == 302
    anon.get("/login/discord")
    with anon.session_transaction() as s:
        state = s["dl"]["s"]
    anon.get(f"/login/discord/callback?state={state}&code=abc")
    assert anon.get("/account").status_code == 200
    # an unknown Discord account gets nothing
    monkeypatch.setattr(dl.requests, "get", lambda *a, **k: R({"id": "999", "username": "x"}))
    other = app.test_client()
    other.get("/login/discord")
    with other.session_transaction() as s:
        state = s["dl"]["s"]
    other.get(f"/login/discord/callback?state={state}&code=abc")
    assert other.get("/account").status_code == 302
    c.post("/account/discord/unlink")
    assert store.user_by_name("manuel").discord_id == ""
    _ = ADMIN_PW


def test_card_tryouts_recap(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store, tid, pids, sent = _setup(app, c, monkeypatch)
    pid = pids[0]
    assert "Public card" in c.get(f"/profiles/{pid}/card").data.decode()
    c.post(f"/profiles/{pid}/card")
    from nexus import docstore
    sr = app.extensions["nexus"]["stats"]
    tok = docstore.read(sr.games(pid).path.parent / "card.json")["token"]
    anon = app.test_client()
    r = anon.get(f"/c/{tok}")
    assert r.status_code == 200 and store.profile(pid).name in r.data.decode()
    c.post(f"/profiles/{pid}/card", data={"off": "1"})
    assert anon.get(f"/c/{tok}").status_code == 404 and anon.get("/c/x").status_code == 404
    # tryouts
    c.post(f"/teams/{tid}/tryouts", data={"act": "add", "riot_id": "Newbie#EUW", "role": "Duelist"})
    c.post(f"/teams/{tid}/tryouts", data={"act": "add", "riot_id": "no tag"})
    items = docstore.read(sr.team_dir(tid) / "tryouts.json")["items"]
    assert [i["riot_id"] for i in items] == ["Newbie#EUW"]
    cid = items[0]["id"]
    c.post(f"/teams/{tid}/tryouts", data={"act": "vote", "id": cid, "vote": "yes"})
    c.post(f"/teams/{tid}/tryouts", data={"act": "trial", "id": cid, "note": "Great comms"})
    c.post(f"/teams/{tid}/tryouts", data={"act": "profile", "id": cid})
    page = c.get(f"/teams/{tid}/tryouts").data.decode()
    assert "Newbie#EUW" in page and "yes 1" in page and "Great comms" in page
    assert store.profile(docstore.read(sr.team_dir(tid) / "tryouts.json")["items"][0]["pid"]).name == "Newbie"
    # recap
    page = c.get(f"/teams/{tid}/recap?weeks=12").data.decode()
    assert "Season recap" in page and "the last 12 weeks" in page
    sent.clear()
    c.post(f"/teams/{tid}/recap")
    assert any("recap of" in (j or {}).get("content", "") for m, u, j in sent)


def test_recap_numbers():
    rows = [{"started_at": f"2026-11-{d:02d}", "agent": "Jett" if d % 3 else "Raze", "map": "Lotus" if d % 2 else "Bind",
             "role": "Duelist", "won": 1.0 if d % 2 else 0.0, "kills": 20, "deaths": 10, "acs": 200 + d * 5, "fk": 1}
            for d in range(20, 0, -1)]
    s = recap.player(rows)
    assert s["games"] == 20 and s["agent"] == "Jett" and s["kd"] == 2.0 and s["best_map"]["map"] == "Lotus"
    assert s["acs_change"] > 0 and len(s["form"]) == 10 and s["first_kills"] == 20
    assert recap.player(rows, since="2026-12-01") == {"games": 0}
    t = recap.team([{"name": "A", "stats": s}, {"name": "B", "stats": {"games": 0}}])
    assert t == {"most_games": "A", "best_kd": "A", "improved": "A"}


def test_passkeys_behind_the_reverse_proxy(app, monkeypatch):  # noqa: F811 (fixture)
    """5.16.3: Nginx Proxy Manager talks http to Nexus and says https in X-Forwarded-Proto: the passkey belongs to the
    https address the browser shows (before: http, so every registration failed)."""
    import webauthn
    setup_admin(app)
    h = {"Host": "nexus.example.ch", "X-Forwarded-Proto": "https"}
    c = app.test_client()
    c.post("/login", data={"username": "manuel", "password": ADMIN_PW}, headers=h)
    r0 = c.post("/account/passkeys/options", headers=h)
    assert r0.status_code == 200, (r0.status_code, r0.headers.get("Location"), r0.data[:200])
    opts = r0.get_json()
    assert opts["rp"]["id"] == "nexus.example.ch"
    seen = {}

    def fake(**kw):
        seen.update(kw)
        return SimpleNamespace(credential_id=b"c2", credential_public_key=b"pk", sign_count=0)
    monkeypatch.setattr(webauthn, "verify_registration_response", fake)
    assert c.post("/account/passkeys", json={"credential": {"id": "x"}}, headers=h).get_json()["ok"]
    assert seen["expected_origin"][0] == "https://nexus.example.ch" and seen["expected_rp_id"] == "nexus.example.ch"
    # a failure says why
    monkeypatch.setattr(webauthn, "verify_registration_response",
                        lambda **kw: (_ for _ in ()).throw(ValueError("Unexpected client data origin")))
    c.post("/account/passkeys/options", headers=h)
    r = c.post("/account/passkeys", json={"credential": {"id": "x"}}, headers=h)
    assert r.status_code == 400 and "made for a different address" in r.get_json()["error"]
    assert "Unexpected client data origin" not in r.get_json()["error"]          # never the exception's own text
    from nexus.web import discordlogin
    assert discordlogin.AUTH


def test_passkeys_when_the_proxy_says_nothing(app, monkeypatch):  # noqa: F811 (fixture)
    """5.16.5: even without X-Forwarded-Proto the https address of the passkey's own host is accepted."""
    import webauthn
    setup_admin(app)
    h = {"Host": "nexus.example.ch"}
    c = app.test_client()
    c.post("/login", data={"username": "manuel", "password": ADMIN_PW}, headers=h)
    assert c.post("/account/passkeys/options", headers=h).get_json()["rp"]["id"] == "nexus.example.ch"
    seen = {}

    def fake(**kw):
        seen.update(kw)
        return SimpleNamespace(credential_id=b"c3", credential_public_key=b"pk", sign_count=0)
    monkeypatch.setattr(webauthn, "verify_registration_response", fake)
    assert c.post("/account/passkeys", json={"credential": {"id": "x"}}, headers=h).get_json()["ok"]
    assert seen["expected_origin"] == ["http://nexus.example.ch", "https://nexus.example.ch"]
