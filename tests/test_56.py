"""5.6: two-factor login, reminders that ask again until answered, the manual reminder through the bot."""
import datetime
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_web import ADMIN_PW, app, setup_admin, synthetic  # noqa: E402,F401

from nexus.stats import reminders as rm  # noqa: E402
from nexus.web import totp, twofactor  # noqa: E402


def test_totp_codes_rfc6238():
    # RFC 6238 test secret (ASCII "12345678901234567890"), SHA-1, last 6 digits of the 8-digit vectors
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert totp.code_at(secret, 59 // 30) == "287082"
    assert totp.code_at(secret, 1111111109 // 30) == "081804"
    assert totp.code_at(secret, 20000000000 // 30) == "353130"
    t = 1111111109.0
    code = totp.code_at(secret, int(t // 30))
    step = totp.check(secret, code, 0, t)
    assert step == int(t // 30)
    assert totp.check(secret, code, step, t) is None                       # never twice
    assert totp.check(secret, totp.code_at(secret, step - 1), 0, t) == step - 1   # clock drift: one step back
    assert totp.check(secret, totp.code_at(secret, step - 3), 0, t) is None
    assert totp.check(secret, "12345", 0, t) is None and totp.check("", code, 0, t) is None
    assert totp.check(secret, code[:3] + " " + code[3:], 0, t) == step     # "123 456" as apps show it
    s = totp.new_secret()
    assert len(s) == 32 and re.fullmatch(r"[A-Z2-7]+", s)
    u = totp.uri(s, "manuel")
    assert u.startswith("otpauth://totp/Nexus:manuel?secret=" + s) and "issuer=Nexus" in u
    assert "<svg" in totp.qr_svg(u)


def test_backup_codes():
    codes, stored = totp.new_backup()
    assert len(codes) == 10 and len(set(codes)) == 10 and all(re.fullmatch(r"[a-z2-9]{4}-[a-z2-9]{4}", c) for c in codes)
    assert codes[0] not in stored                                           # only hashes are kept
    left = totp.use_backup(stored, codes[0].upper())
    assert left is not None and totp.backup_left(left) == 9
    assert totp.use_backup(left, codes[0]) is None                         # used up
    assert totp.use_backup(stored, "nope-nope") is None and totp.use_backup("garbage", codes[1]) is None


def _now_code(store, uid, back: int = 0):
    u = store.user(uid)
    return totp.code_at(u.totp_secret, totp.now_step() - back)


def test_two_factor_login(app):  # noqa: F811 (fixture)
    twofactor._fails.clear()
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    uid = store.user_by_name("manuel").id
    assert "Two-factor login" in c.get("/account").data.decode()
    page = c.get("/account/two-factor").data.decode()
    assert "<svg" in page and "Setup key" in page
    with c.session_transaction() as s:
        secret = s["tf_new"]
    c.post("/account/two-factor", data={"action": "on", "code": "000000"})
    assert not store.user(uid).two_factor
    r = c.post("/account/two-factor", data={"action": "on", "code": totp.code_at(secret, totp.now_step())})
    page = r.data.decode()
    codes = re.findall(r"<span>([a-z2-9]{4}-[a-z2-9]{4})</span>", page)
    assert len(codes) == 10 and store.user(uid).two_factor
    assert c.get("/account").status_code == 200                              # this browser stays logged in
    # the password alone doesn't log in
    anon = app.test_client()
    r = anon.post("/login?next=/account", data={"username": "manuel", "password": ADMIN_PW})
    assert r.status_code == 302 and r.headers["Location"].endswith("/login/code")
    assert anon.get("/account").status_code == 302                          # not logged in yet
    assert "authenticator app" in anon.get("/login/code").data.decode()
    assert anon.post("/login/code", data={"code": "000000"}).status_code == 401
    # the code used to turn it on can't be used again; the next one (a phone clock a bit ahead) counts
    r = anon.post("/login/code", data={"code": _now_code(store, uid, -1)})
    assert r.status_code == 302 and r.headers["Location"].endswith("/account")
    assert anon.get("/account").status_code == 200
    # a backup code works once
    b = app.test_client()
    b.post("/login", data={"username": "manuel", "password": ADMIN_PW})
    r = b.post("/login/code", data={"code": codes[0]}, follow_redirects=True)
    assert "backup code: 9 left" in r.data.decode()
    b2 = app.test_client()
    b2.post("/login", data={"username": "manuel", "password": ADMIN_PW})
    assert b2.post("/login/code", data={"code": codes[0]}).status_code == 401
    # five wrong codes end the attempt (the used backup code was the first)
    for _ in range(3):
        assert b2.post("/login/code", data={"code": "111111"}).status_code == 401
    r = b2.post("/login/code", data={"code": "111111"})
    assert r.status_code == 302 and "/login" in r.headers["Location"] and "code" not in r.headers["Location"]
    twofactor._fails.clear()
    # the app's API needs the code too
    r = app.test_client().post("/api/companion/login", json={"username": "manuel", "password": ADMIN_PW})
    assert r.status_code == 401 and r.get_json()["need_code"]
    r = app.test_client().post("/api/companion/login", json={"username": "manuel", "password": ADMIN_PW, "code": codes[1]})
    assert r.status_code == 200 and r.get_json()["token"].startswith("vc_")
    # a reset link doesn't get past it
    token = store.add_token("reset", 60, user_id=uid)
    r = app.test_client().post(f"/reset/{token}", data={"password": "another-pw-123", "password2": "another-pw-123"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/login")
    # off: needs the password and a code
    c = app.test_client()
    c.post("/login", data={"username": "manuel", "password": "another-pw-123"})
    c.post("/login/code", data={"code": codes[2]})
    assert "backup codes left" in c.get("/account/two-factor").data.decode()
    c.post("/account/two-factor/change", data={"action": "off", "password": "wrong", "code": codes[3]})
    assert store.user(uid).two_factor
    r = c.post("/account/two-factor/change", data={"action": "backup", "code": codes[3]})
    new = re.findall(r"<span>([a-z2-9]{4}-[a-z2-9]{4})</span>", r.data.decode())
    assert len(new) == 10 and totp.use_backup(store.user(uid).totp_backup, codes[4]) is None   # old ones gone
    c.post("/account/two-factor/change", data={"action": "off", "password": "another-pw-123", "code": new[0]})
    assert not store.user(uid).two_factor
    r = app.test_client().post("/login", data={"username": "manuel", "password": "another-pw-123"})
    assert r.status_code == 302 and not r.headers["Location"].endswith("/login/code")


def test_admin_turns_it_off(app):  # noqa: F811 (fixture)
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    c.post("/admin/users", data={"username": "teammate", "password": "teammate-pw-1"})
    uid = store.user_by_name("teammate").id
    store.set_two_factor(uid, totp.new_secret(), totp.new_backup()[1])
    assert "2FA" in c.get("/admin/users").data.decode()
    assert "Turn two-factor off for teammate" in c.get(f"/admin/users/{uid}").data.decode()
    c.post(f"/admin/users/{uid}/two-factor-off")
    assert not store.user(uid).two_factor
    other = app.test_client()
    other.post("/login", data={"username": "teammate", "password": "teammate-pw-1"})
    assert other.post(f"/admin/users/{uid}/two-factor-off").status_code == 403


COL = {"day": "2026-12-05", "date": "2026-12-05", "kind": "match", "ours": True, "time": "20:00"}


def test_reminder_asks_again():
    now = datetime.datetime(2026, 12, 1, 12, 0)
    r = rm.clean({"on": ["match"], "to": ["discord"], "who": "unanswered", "mode": "before", "amount": 2, "unit": "d",
                  "again": "12"}, now)
    r["id"] = "abcd1234"
    assert r["again"] == 12 and "again every 12 h" in rm.describe(r)
    assert [k for k, _ in rm.times(r, COL)] == ["abcd1234|2026-12-05", "abcd1234|2026-12-05#1",
                                                "abcd1234|2026-12-05#2", "abcd1234|2026-12-05#3"]
    sent: dict = {}
    first = datetime.datetime(2026, 12, 3, 20, 1)
    assert rm.due([r], [COL], first, sent) == [(r, COL)]
    rm.mark(sent, r, COL, first)
    assert rm.due([r], [COL], datetime.datetime(2026, 12, 4, 7, 59), sent) == []
    assert rm.due([r], [COL], datetime.datetime(2026, 12, 4, 8, 1), sent) == [(r, COL)]
    late = datetime.datetime(2026, 12, 5, 9, 0)                             # Nexus was off: one message, not two
    rm.mark(sent, r, COL, late)
    assert rm.due([r], [COL], late, sent) == []
    assert rm.due([r], [COL], datetime.datetime(2026, 12, 5, 20, 0), sent) == []        # started
    # only for "unanswered", and only the offered steps
    assert "again" not in rm.clean({"on": ["match"], "to": ["app"], "who": "all", "again": "12"}, now)
    assert "again" not in rm.clean({"on": ["match"], "to": ["app"], "who": "unanswered", "again": "5"}, now)
    plain = {**rm.clean({"on": ["match"], "to": ["app"], "who": "unanswered", "mode": "before", "amount": 2,
                         "unit": "d"}, now), "id": "x"}
    assert len(rm.times(plain, COL)) == 1 and "again" not in rm.describe(plain)


def test_manual_reminder_through_bot(app, monkeypatch):  # noqa: F811 (fixture)
    from test_498 import CHAN, _setup
    c = setup_admin(app)
    store, tid, _pids, sent = _setup(app, c, monkeypatch)
    page = c.get(f"/teams/{tid}/premier/availability").data.decode()
    assert "Remind the ones who haven" in page                              # no webhook, but the bot is there
    r = c.post(f"/teams/{tid}/premier/availability/remind", follow_redirects=True)
    assert r.status_code == 200
    msgs = [j for m, u, j in sent if u.endswith(f"/channels/{CHAN}/messages")]
    if msgs:                                     # something is coming up for the premier team in the fixture
        assert "No answer yet" in msgs[0]["content"]
        assert msgs[0]["components"] and msgs[0]["components"][0]["components"][1]["label"] == "Yes"
    else:
        assert "Everyone has answered" in r.data.decode()
