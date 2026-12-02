"""5.9: an email when an account logs in from an address it never logged in from before."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import ADMIN_PW, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.web import mail, security  # noqa: E402


def test_same_place():
    assert security.same_place("85.1.2.3", "85.1.2.200")                     # same /24
    assert not security.same_place("85.1.2.3", "85.1.3.3")
    assert security.same_place("2a02:aa1:1:2:aaaa::1", "2a02:aa1:1:2:bbbb::9")  # same /64
    assert not security.same_place("2a02:aa1:1:2::1", "2a02:aa1:1:3::1")
    assert not security.same_place("85.1.2.3", "2a02::1") and not security.same_place("", "85.1.2.3")
    assert security.same_place("weird", "weird") and not security.same_place("weird", "other")
    ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    assert security.device_of(ua) == "Chrome on Windows"
    assert security.device_of("python-requests/2.32") == "the Nexus app" and security.device_of("") == "unknown"


def test_login_mail(app, monkeypatch):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    sent = []
    monkeypatch.setattr(mail, "send", lambda st, to, subject, body, timeout=15: sent.append((to, subject, body)))
    store.set("smtp_host", "mail.example.com")
    store.set("smtp_from", "nexus@example.com")
    c.post("/account", data={"display_name": "adv1ce#LFT", "email": "me@example.com", "login_mail": "1"})
    assert 'name="login_mail" value="1" checked' in c.get("/account").data.decode()

    def login(ip, ua="Mozilla/5.0 (Windows NT 10.0) Chrome/131.0"):
        return app.test_client().post("/login", data={"username": "manuel", "password": ADMIN_PW},
                                      environ_base={"REMOTE_ADDR": ip}, headers={"User-Agent": ua})

    login("85.1.2.3")                                     # the first login in the log: nothing to compare with
    assert sent == []
    login("85.1.2.77")                                    # same network
    assert sent == []
    login("203.0.113.9")                                  # new
    assert len(sent) == 1
    to, subject, body = sent[0]
    assert to == "me@example.com" and "new address" in subject
    assert "203.0.113.9" in body and "Chrome on Windows" in body and "/account" in body and "password" in body
    login("203.0.113.10")                                 # known now
    assert len(sent) == 1
    # the Nexus app's login counts too
    app.test_client().post("/api/companion/login", json={"username": "manuel", "password": ADMIN_PW},
                           environ_base={"REMOTE_ADDR": "198.51.100.4"})
    assert len(sent) == 2 and "Nexus app" in sent[1][2]
    # turned off: no more mails, the log still has it
    c.post("/account", data={"display_name": "adv1ce#LFT", "email": "me@example.com"})
    assert 'name="login_mail" value="1" checked' not in c.get("/account").data.decode()
    login("192.0.2.50")
    assert len(sent) == 2 and store.events(1, ["login"])[0]["ip"] == "192.0.2.50"
    # no email address: nothing to send
    c.post("/account", data={"display_name": "adv1ce#LFT", "email": "", "login_mail": "1"})
    login("100.64.0.1")
    assert len(sent) == 2
