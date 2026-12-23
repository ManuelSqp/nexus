"""5.160.1: wrong passwords at the same moment, links in emails, the login cookie, the data folder, push addresses."""
import re
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
import requests

from helpers import ADMIN_PW, make_user, setup_admin
from nexus.web import mail, push, serve, twofactor
from nexus.web.limits import Limit
from nexus.web.security import is_local

EVIL = {"X-Forwarded-Host": "evil.example", "X-Forwarded-Proto": "https"}


@pytest.fixture
def live(app):
    """Nexus on its real web server: eight threads, the proxy's headers as they really arrive."""
    setup_admin(app)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    threading.Thread(target=serve, args=(app, "127.0.0.1", port), daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            _http().get(base + "/login", timeout=2)
            break
        except requests.ConnectionError:
            time.sleep(0.05)
    return base


def _http():
    s = requests.Session()
    s.trust_env = False
    return s


@pytest.fixture
def mails(monkeypatch):
    out = []
    monkeypatch.setattr(mail, "send", lambda store, to, subject, body, *a, **k: out.append(body))
    monkeypatch.setattr(mail, "configured", lambda store: True)
    return out


def _admin(app):
    return next(u for u in app.extensions["nexus"]["store"].users() if u.is_admin)


def test_guesses_at_the_same_moment(app, live):
    name = _admin(app).username

    def guess(i, ip="203.0.113.5", who=name):
        return _http().post(live + "/login", data={"username": who, "password": f"wrong {i}"}, headers={"X-Real-IP": ip}).status_code
    with ThreadPoolExecutor(20) as ex:
        got = list(ex.map(guess, range(40)))
    assert got.count(401) == 5 and got.count(429) == 35
    ok = _http().post(live + "/login", data={"username": name, "password": ADMIN_PW}, headers={"X-Real-IP": "198.51.100.7"}, allow_redirects=False)
    assert ok.status_code == 302                                                       # from home you still get in
    with ThreadPoolExecutor(20) as ex:
        spread = list(ex.map(lambda i: guess(i, f"203.0.113.{i + 10}"), range(60)))
    assert spread.count(401) == 25                                                     # one name from many addresses: 30 in all
    with ThreadPoolExecutor(20) as ex:
        names = list(ex.map(lambda i: guess(i, "192.0.2.9", f"user{i}"), range(60)))
    assert names.count(401) == 40                                                      # many names from one address


def test_a_right_password_clears_the_wrong_ones():
    lim = Limit(60)
    for _ in range(4):
        assert lim.take(both=("a", 5), name=("n", 30)) == ""
    assert lim.take(both=("a", 5), name=("n", 30)) == "" and lim.take(both=("a", 5), name=("n", 30)) == "both"
    lim.right("a", "n")
    assert lim.count("a") == 0 and lim.count("n") == 4 and lim.take(both=("a", 5)) == ""
    old = Limit(0.05)
    assert old.take(a=("a", 1)) == "" and old.take(a=("a", 1)) == "a"
    time.sleep(0.06)
    assert old.take(a=("a", 1)) == ""


def test_codes_at_the_same_moment(monkeypatch):
    monkeypatch.setattr(twofactor, "_fails", {})
    with ThreadPoolExecutor(20) as ex:
        assert sum(ex.map(lambda _i: twofactor.take(7), range(200))) == twofactor.FAILS_PER_USER
    twofactor.right(7)
    assert twofactor.take(7)


def test_mail_links_go_to_the_admins_address(app, live, mails):
    store, me = app.extensions["nexus"]["store"], _admin(app)
    store.update_user(me.id, email="me@example.org")
    store.set("site_url", "https://nexus.example")
    s = _http()
    assert s.post(live + "/login", data={"username": me.username, "password": ADMIN_PW}, allow_redirects=False).status_code == 302
    s.get(live + "/")                                                                  # the admin at home, by IP: stays the public one
    assert store.get("site_url") == "https://nexus.example"
    for headers in (EVIL, {"Host": "evil.example"}):
        _http().post(live + "/forgot", data={"who": me.username}, headers=headers)
    assert len(mails) == 2 and all(re.search(r"https?://\S+", m)[0].startswith("https://nexus.example/reset/") for m in mails)
    for _ in range(4):
        _http().post(live + "/forgot", data={"who": me.username}, headers={"X-Real-IP": "203.0.113.77"})
    assert len(mails) == 3                                                             # three an hour for one account
    s.get(live + "/", headers={"X-Forwarded-Host": "new.example", "X-Forwarded-Proto": "https"})
    assert store.get("site_url") == "https://new.example"                              # the admin opens it somewhere new


def test_another_users_visit_doesnt_move_the_address(app):
    admin, store = setup_admin(app), app.extensions["nexus"]["store"]
    eve = make_user(app, admin, "eve")
    store.set("site_url", "https://nexus.example")
    assert eve.get("/", headers=EVIL).status_code == 200
    assert store.get("site_url") == "https://nexus.example"
    assert is_local("http://10.1.1.5:10070") and is_local("http://nexus:80") and not is_local("https://nexus.example")


def test_the_cookie_is_secure_on_https(app, live):
    data = {"username": _admin(app).username, "password": ADMIN_PW}
    https = _http().post(live + "/login", data=data, headers={"X-Forwarded-Proto": "https"}, allow_redirects=False).headers["Set-Cookie"]
    http = _http().post(live + "/login", data=data, allow_redirects=False).headers["Set-Cookie"]
    assert "; Secure" in https and "; Secure" not in http


def test_the_data_folder_and_push(app, monkeypatch):
    assert app.extensions["nexus"]["store"].data_dir.stat().st_mode & 0o007 == 0
    to = {"push.example": "93.184.216.34", "nas.example": "10.1.1.4"}
    monkeypatch.setattr(socket, "getaddrinfo", lambda h, p, **k: [(2, 1, 6, "", (to[h], p))])
    assert push.outside("https://push.example/x") and not push.outside("https://nas.example/x")
