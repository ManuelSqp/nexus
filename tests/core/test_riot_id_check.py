"""5.24.1: the Riot ID check when adding or editing a player (riotcheck.py), deleting an account waits for a running
stats sync, and more names for the game's first-person idles."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, make_user, setup_admin  # noqa: E402

from nexus import henrik  # noqa: E402
from nexus.stats import fprig  # noqa: E402
from nexus.web import riotcheck, twofactor  # noqa: E402

ROOT = Path(__file__).parents[2]
FORM = {"region": "eu", "platform": "pc", "mode": "both", "language": "English", "playbook": ""}


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    riotcheck._cache.clear()
    riotcheck._asks.clear()
    monkeypatch.setattr(twofactor, "_fails", {})
    yield
    riotcheck._cache.clear()
    riotcheck._asks.clear()


def _fake(monkeypatch, answers: dict):
    """answers: "name#tag" (lower) -> account data, or an HenrikError to raise."""
    calls = []

    def account(client, name, tag):
        calls.append(f"{name}#{tag}")
        a = answers.get(f"{name}#{tag}".lower())
        if isinstance(a, Exception):
            raise a
        if a is None:
            raise henrik.HenrikError(henrik.UNKNOWN_ID, status=404, code=22)
        return a
    monkeypatch.setattr(henrik, "account", account)
    return calls


def _store(app):
    return app.extensions["nexus"]["store"]


def test_check_states(app, monkeypatch):  # noqa: F811
    store = _store(app)
    calls = _fake(monkeypatch, {"adv1ce#lft": {"name": "adv1ce", "tag": "LFT", "region": "na", "account_level": 120},
                                "quiet#1": {"name": "quiet", "tag": "1", "region": None},
                                "busy#1": henrik.HenrikError(henrik.BUSY, status=429, code=0),
                                "noreg#1": henrik.HenrikError(henrik.NO_REGION, status=404, code=23)})
    r = riotcheck.check(store, "ADV1CE", "#lft")
    assert r == {"state": "found", "msg": "", "name": "adv1ce", "tag": "LFT", "region": "na", "level": 120}
    assert riotcheck.check(store, "adv1ce", "LFT")["state"] == "found" and calls == ["ADV1CE#lft"]   # kept 10 minutes
    assert riotcheck.check(store, "nobody", "x") == {"state": "unknown", "msg": henrik.UNKNOWN_ID}
    assert riotcheck.check(store, "quiet", "1")["state"] == "no_region"
    assert riotcheck.check(store, "noreg", "1") == {"state": "no_region", "msg": henrik.NO_REGION}
    assert riotcheck.check(store, "busy", "1")["state"] == "offline"                       # busy: no check
    assert riotcheck.check(store, "", "1")["state"] == "empty"
    store.set("henrik_api_key", "")
    assert riotcheck.check(store, "someone", "1")["state"] == "nokey"


def test_the_endpoint_and_its_limit(app, monkeypatch):  # noqa: F811
    c = setup_admin(app)
    _fake(monkeypatch, {"adv1ce#lft": {"name": "adv1ce", "tag": "LFT", "region": "eu"}})
    assert c.get("/profiles/check-riot-id?name=adv1ce&tag=LFT").get_json()["state"] == "found"
    for _ in range(riotcheck.LIMIT):
        c.get("/profiles/check-riot-id?name=x&tag=y")
    assert c.get("/profiles/check-riot-id?name=adv1ce&tag=LFT").get_json()["state"] == "offline"   # 30 per 10 min
    assert app.test_client().get("/profiles/check-riot-id?name=a&tag=b").status_code in (302, 401)


def test_adding_a_player(app, monkeypatch):  # noqa: F811
    from nexus import pipeline
    c = setup_admin(app)
    store = _store(app)

    def no_matches(cfg):
        raise henrik.HenrikError(henrik.OFFLINE)
    monkeypatch.setattr(pipeline, "get_client", no_matches)          # the player page: no match list from tests
    _fake(monkeypatch, {"adv1ce#lft": {"name": "adv1ce", "tag": "LFT", "region": "na"},
                        "quiet#1": {"name": "Quiet", "tag": "1", "region": ""}})
    r = c.post("/profiles/new", data={**FORM, "name": "nobody", "tag": "x"})
    page = r.data.decode()
    assert r.status_code == 200 and "Riot doesn&#39;t know this Riot ID" in page and 'name="anyway"' in page
    assert all(p.name != "nobody" for p in store.profiles(store.user_by_name("manuel").id))
    r = c.post("/profiles/new", data={**FORM, "name": "nobody", "tag": "x", "anyway": "1"})     # a brand-new account
    assert r.status_code == 302
    r = c.post("/profiles/new", data={**FORM, "name": "ADV1CE", "tag": "lft"})
    pid = int(r.headers["Location"].rstrip("/").split("/")[-1])
    p = store.profile(pid)
    assert (p.name, p.tag, p.region) == ("adv1ce", "LFT", "na")                    # as Riot writes it, where it plays
    page = c.get(f"/profiles/{pid}").data.decode()
    assert "Region set to NA: that&#39;s where this account plays." in page
    r = c.post("/profiles/new", data={**FORM, "name": "quiet", "tag": "1"})
    assert r.status_code == 302
    assert "play one match with it (a Deathmatch is enough)" in c.get(r.headers["Location"]).data.decode().replace("Play", "play")
    assert 'id="rid-state"' in c.get("/profiles/new").data.decode() and "/profiles/check-riot-id" in c.get("/profiles/new").data.decode()


def test_editing_checks_only_a_new_riot_id(app, monkeypatch):  # noqa: F811
    c = setup_admin(app)
    store = _store(app)
    pid = add_profile(c, "adv1ce", "#LFT")                       # conftest: HenrikDev "offline", no check
    calls = _fake(monkeypatch, {"adv1ce#lft": {"name": "adv1ce", "tag": "LFT", "region": "na"}})
    r = c.post(f"/profiles/{pid}/edit", data={**FORM, "name": "adv1ce", "tag": "LFT", "language": "German"})
    assert r.status_code == 302 and calls == [] and store.profile(pid).region == "eu"   # same Riot ID: unchecked
    r = c.post(f"/profiles/{pid}/edit", data={**FORM, "name": "gone", "tag": "LFT"})
    assert r.status_code == 200 and store.profile(pid).name == "adv1ce" and calls == ["gone#LFT"]


def test_deleting_waits_for_a_stats_sync(app):  # noqa: F811
    admin = setup_admin(app)
    store = _store(app)
    stats = app.extensions["nexus"]["stats"]
    c = make_user(app, admin, "burn")
    pid = add_profile(c, "burn", "#EU1")
    u = store.user_by_name("burn")
    stats._state[f"import:{pid}"] = {"status": "running", "log": [], "error": "", "t": 0}
    assert stats.busy_for([pid]) and not stats.busy_for([pid + 1]) and not stats.busy_for([], [pid])
    assert "Your stats are being updated right now" in c.get("/account/delete").data.decode()
    c.post("/account/delete", data={"confirm": "burn", "password": "user-pass-123"})
    assert store.user(u.id) is not None
    stats._state[f"import:{pid}"]["status"] = "done"
    stats._state[f"tips:{pid}:ascent:competitive"] = {"status": "queued", "log": [], "error": "", "t": 0}
    assert stats.busy_for([pid]) and not stats.busy_for([pid * 10 + 1])
    stats._state[f"tips:{pid}:ascent:competitive"]["status"] = "done"
    c.post("/account/delete", data={"confirm": "burn", "password": "user-pass-123"})
    assert store.user(u.id) is None


@pytest.mark.parametrize("folder,code,have,want", [
    ("Sidearms", "Revolver", ["fp_pistol_idle", "fp_rifle_idle"], "fp_pistol_idle"),
    ("Sidearms", "Revolver", ["fp_sheriff_idle", "fp_pistol_idle"], "fp_sheriff_idle"),     # its name in the game
    ("Sidearms", "Revolver", ["fp_rifle_idle"], None),                                     # still not the rifle idle
    ("HvyMachineGuns", "LMG", ["fp_lmg_idle", "fp_rifle_idle"], "fp_lmg_idle"),
    ("Snipers", "Bolt", ["fp_sniper_idle", "fp_rifle_idle"], "fp_sniper_idle"),
    ("SMGs", "MP5", ["fp_rifle_idle"], "fp_rifle_idle"),
    ("Rifles", "Carbine", ["fp_carbine_idle", "fp_rifle_idle"], "fp_carbine_idle")])
def test_more_idle_names(folder, code, have, want):
    gun = Path("Export/ShooterGame/Content/Equippables/Guns") / folder / code / "S0/1P/Models/GN_x.usda"
    assert fprig.idle_for(gun, {h: Path(f"/x/{h}.usda") for h in have}) == want


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Checking the Riot ID…", "Found: {x}, plays in {y}.", "Region set to {x}: that's where this account plays.",
              "Save anyway (a brand-new account HenrikDev doesn't know yet)", "Your stats are being updated right now. Try again in a minute."):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 24, 1)
    assert "## 5.24.1" in (ROOT / "CHANGELOG.md").read_text()
