"""5.5: forgot password (email or an admin's link), invite links, the setup wizard."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from helpers import ADMIN_PW, add_profile, setup_admin  # noqa: E402,F401

from nexus.web import mail  # noqa: E402


def test_tokens(app):  # noqa: F811 (fixture)
    store = app.extensions["nexus"]["store"]
    t = store.add_token("reset", 60, user_id=1)
    assert store.token(t, "reset")["user_id"] == 1 and store.token(t, "invite") is None
    store.use_token(t)
    assert store.token(t, "reset") is None
    old = store.add_token("invite", -1, profile_id=3)
    assert store.token(old, "invite") is None                                 # expired
    a = store.add_token("invite", 60, profile_id=3)
    store.drop_tokens("invite", profile_id=3)
    assert store.token(a, "invite") is None and store.token("nope", "invite") is None


def test_forgot_and_reset(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    uid = store.user_by_name("manuel").id
    anon = app.test_client()
    page = anon.get("/login").data.decode()
    assert "/forgot" in page
    assert "can't send emails" in anon.get("/forgot").data.decode()
    sent = []
    monkeypatch.setattr(mail, "send", lambda st, to, subject, body, timeout=15: sent.append((to, body)))
    store.set("smtp_host", "mail.example.com")
    store.set("smtp_from", "nexus@example.com")
    c.post("/account", data={"display_name": "adv1ce#LFT", "email": "m@example.com"})
    assert store.user(uid).email == "m@example.com"
    r = anon.post("/forgot", data={"who": "nobody"})
    assert "is on its" in r.data.decode() and not sent                      # same answer, nothing sent
    anon.post("/forgot", data={"who": "M@example.com"})
    assert sent and sent[0][0] == "m@example.com"
    url = re.search(r"https?://\S+/reset/(\S+)", sent[0][1])
    token = url.group(1)
    assert "New password" in anon.get(f"/reset/{token}").data.decode()
    r = anon.post(f"/reset/{token}", data={"password": "new-password-123", "password2": "new-password-123"})
    assert r.status_code == 302 and store.verify_login("manuel", "new-password-123")
    assert anon.get(f"/reset/{token}").status_code == 410                     # used
    r = app.test_client()
    r.post("/login", data={"username": "manuel", "password": "new-password-123"})
    made = r.post(f"/admin/users/{uid}/reset-link").data.decode()
    assert "/reset/" in made and "Copy" in made
    assert "Make a password reset link" in r.get(f"/admin/users/{uid}").data.decode()
    _ = ADMIN_PW


def test_invite_and_wizard(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = add_profile(c)
    mate = add_profile(c, name="m1stake", tag="#2go")
    owner = store.user_by_name("manuel").id
    tid = store.create_team(owner, "Peek911")
    store.update_team(tid, members=[{"pid": me, "kind": "starter", "user_id": owner}, {"pid": mate, "kind": "starter"}])
    page = c.get(f"/teams/{tid}/settings").data.decode()
    assert 'id="invites"' in page and f"/teams/{tid}/invite/{mate}" in page
    made = c.post(f"/teams/{tid}/invite/{mate}").data.decode()
    token = re.search(r"/invite/([A-Za-z0-9_\-]{16,})", made).group(1)
    anon = app.test_client()
    page = anon.get(f"/invite/{token}").data.decode()
    assert "Join Peek911" in page and "m1stake#2go" in page
    r = anon.post(f"/invite/{token}", data={"username": "m1stake", "password": "pw-mate-12345", "password2": "pw-mate-12345",
                                            "email": "mate@example.com"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/welcome")
    u = store.user_by_name("m1stake")
    assert u.display_name == "m1stake#2go" and u.email == "mate@example.com" and store.has_team_access(tid, u.id)
    assert next(m for m in store.team(tid).member_list if m["pid"] == mate)["user_id"] == u.id
    assert anon.get(f"/invite/{token}").status_code == 410
    page = anon.get("/welcome").data.decode()
    assert "Your account" in page and "Invite your teammates" not in page          # not an owner
    page = anon.get("/welcome?step=player").data.decode()
    assert "m1stake#2go" in page and "Role quiz" in anon.get("/welcome?step=quiz").data.decode()
    assert "Start the quiz" in anon.get(f"/profiles/{mate}/role-quiz").data.decode()   # his own quiz now
    assert c.post(f"/teams/{tid}/invite/{mate}").status_code == 302                  # already linked
    page = c.get("/welcome?step=invite").data.decode()
    assert "Everyone in your team has an account" in page
    c.post("/welcome", data={"act": "done"})
    import json
    assert json.loads(store.user(owner).prefs)["welcome_done"]


def test_mail_settings(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    c.post("/settings/mail", data={"smtp_host": "mail.example.com", "smtp_port": "587", "smtp_user": "u", "smtp_password": "secret",
                                   "smtp_from": "Nexus <n@example.com>", "smtp_security": "bogus"})
    assert store.get("smtp_security") == "starttls" and store.get("smtp_password") == "secret" and mail.configured(store)
    c.post("/settings/mail", data={"smtp_host": "mail.example.com", "smtp_password": ""})
    assert store.get("smtp_password") == "secret"                                  # empty keeps it
    page = c.get("/settings?page=connections").data.decode()
    assert 'id="mail"' in page and 'value="secret"' not in page
    r = c.post("/settings/mail", data={"smtp_host": "mail.example.com", "test": "1"})
    assert r.status_code == 302                                                    # no own email: a message, no crash
    import smtplib
    assert "username or password" in mail.describe(smtplib.SMTPAuthenticationError(535, b"no"))
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 5, 0)
