"""5.133.0: Account › Login name: change the name you log in with (not the in-game name), with the current password.
Same rules as a new account; "Manuel" and "manuel" are the same name; you stay logged in; the security log has it.
The online lists show the account name, not the in-game name."""
import json
from pathlib import Path

from helpers import ADMIN_PW, login, make_user, setup_admin

ROOT = Path(__file__).parents[2]


def test_change_login_name(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    make_user(app, a, "mate")
    me = store.user_by_name("manuel")
    assert 'id="login-name"' in a.get("/account").get_data(as_text=True)

    def change(name, pw=ADMIN_PW):
        a.post("/account/username", data={"username": name, "current": pw})
        return store.user(me.id).username

    assert change("adv1ce", pw="wrong-password") == "manuel"             # wrong password: nothing
    assert change("ab") == "manuel" and change("no spaces") == "manuel"    # same rules as a new account
    assert change("MATE") == "manuel"                                       # taken (upper/lower case is the same name)
    assert change("Adv1ce") == "Adv1ce"
    assert a.get("/account").status_code == 200                             # still logged in
    assert change("adv1ce") == "adv1ce"                                     # only the case: allowed for yourself
    assert login(app, "adv1ce", ADMIN_PW).get("/account").status_code == 200
    assert store.verify_login("manuel", ADMIN_PW) is None                   # the old name doesn't log in any more
    log = store._all("SELECT kind, detail FROM events WHERE kind = 'username_changed' ORDER BY id")
    assert [r["detail"] for r in log] == ["manuel → Adv1ce", "Adv1ce → adv1ce"]


def test_online_lists_show_the_account_name(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    store.update_user(me.id, display_name="adv1ce#LFT")                     # the in-game name
    people = a.get("/api/online").get_json()["people"]
    assert [p["name"] for p in people] == ["manuel"]
    tid = store.create_team(me.id, "Peek")
    team = a.get(f"/api/teams/{tid}/online").get_json()["people"]
    assert team[0]["name"] == "manuel"


def test_texts():
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text(encoding="utf-8"))
    for k in ("Login name", "Change login name", "Login name changed", "That's already your login name.",
              "Your login name is now {x}. Use it the next time you log in.", "Username must have 3 to 32 characters.",
              "Username may only contain letters, digits, - _ and ."):
        assert k in de and "ß" not in de[k], k
