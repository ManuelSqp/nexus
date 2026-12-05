"""5.30: one coaching playbook per team (web/teamplaybook.py, store.playbook_team, coach/engine.load_playbooks).

The coach judges every player of a team against the team's playbook, with the player's own on top (left out when it's
the same text). Teammates with their own account who linked themselves to a player get it for their own player with
that Riot ID. Owner and managers change it, everyone in the team reads it; a player's own copy can be cleared by
whoever owns that player."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, make_user, setup_admin  # noqa: E402

from nexus import i18n  # noqa: E402
from nexus.coach import engine  # noqa: E402

ROOT = Path(__file__).parents[2]
TEAM_PB = """principles:
  - "Trade every entry."
maps:
  Ascent:
    executes:
      - "A split at 0:45"
  Bind:
    executes:
      - "B long fast"
"""
OWN_PB = """principles:
  - "I lurk B on attack."
"""


# ------------------------------------------------------------------------------------------------ the coach
def test_team_first_then_the_players_own(tmp_path):
    team, own = tmp_path / "team.yaml", tmp_path / "own.yaml"
    team.write_text(TEAM_PB)
    own.write_text(OWN_PB)
    out = engine.load_playbooks(own, team, "Ascent")
    assert out.index("Team playbook (judge decisions against this):") < out.index(engine.OWN_TITLE)
    assert "A split at 0:45" in out and "B long fast" not in out and "I lurk B on attack." in out
    assert engine.playbook_note(own, team) == "the team's, with the player's own on top"
    own.write_text(TEAM_PB + "\n")                                  # an old copy of the team's: sent once
    assert engine.load_playbooks(own, team, "Ascent") == engine.load_playbook(team, "Ascent")
    assert engine.playbook_note(own, team) == "the team's"
    assert engine.load_playbooks(own, None, "Ascent") == engine.load_playbook(own, "Ascent")   # no team: as before
    assert engine.load_playbooks(own, tmp_path / "none.yaml", "Ascent") == engine.load_playbook(own, "Ascent")
    assert engine.playbook_note(own, None) == "the player's own" and engine.playbook_note(None, None) == ""
    assert engine.load_playbooks(None, None, "Ascent") == ""


def _setup(app):
    admin = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    a = add_profile(admin, "adv1ce", "#LFT")
    b = add_profile(admin, "Mate", "#EU1")
    tid = store.create_team(me.id, "Peek")
    store.update_team(tid, members=[{"pid": a, "kind": "starter"}, {"pid": b, "kind": "starter"}])
    return admin, store, me, a, b, tid


def test_which_team_and_the_jobs_config(app):
    admin, store, me, a, b, tid = _setup(app)
    pa = store.profile(a)
    assert store.playbook_team(pa) is None                          # a team, but no playbook yet
    assert store.build_config(pa).coach.team_playbook == ""
    store.set_team_playbook(tid, TEAM_PB)
    assert store.playbook_team(pa).id == tid
    cfg = store.build_config(pa)
    assert cfg.coach.team_playbook == str(store.team_playbook_path(tid)) and Path(cfg.coach.team_playbook).read_text() == TEAM_PB
    assert cfg.coach.playbook.endswith(f"profiles/{a}/playbook.yaml")
    # in two teams with a playbook: the older one's
    t2 = store.create_team(me.id, "Second")
    store.update_team(t2, members=[{"pid": a, "kind": "sub"}])
    store.set_team_playbook(t2, OWN_PB)
    assert store.playbook_team(pa).id == tid
    # a teammate with his own account who plays as Mate#EU1 in the team: his own Mate#EU1 gets it too
    mate = make_user(app, admin, "mate")
    mu = store.user_by_name("mate")
    store.add_team_access(tid, mu.id)
    own = add_profile(mate, "Mate", "#EU1")
    assert store.playbook_team(store.profile(own)) is None          # not linked yet
    t = store.team(tid)
    store.update_team(tid, members=[m if m["pid"] != b else {**m, "user_id": mu.id} for m in t.member_list])
    assert store.playbook_team(store.profile(own)).id == tid
    other = add_profile(mate, "Smurf", "#EU9")
    assert store.playbook_team(store.profile(other)) is None        # another Riot ID: no
    store.set_team_playbook(tid, "")
    assert not store.team_playbook_path(tid).exists() and store.playbook_team(pa).id == t2


# ------------------------------------------------------------------------------------------------ the page
def test_owner_edits_the_team_reads(app):
    admin, store, me, a, b, tid = _setup(app)
    page = admin.get(f"/teams/{tid}/playbook").data.decode()
    assert 'id="playbook"' in page and "readonly" not in page.split('id="playbook"')[1].split(">")[0]
    assert "Insert example" in page and "Team playbook" in page
    assert f'href="/teams/{tid}/playbook"' in admin.get(f"/teams/{tid}/notes").data.decode()       # in the menu
    r = admin.post(f"/teams/{tid}/playbook", data={"playbook": "maps: [Ascent]"})
    assert r.status_code == 400 and b"must list each map by name" in r.data and not store.team_playbook(tid)
    assert admin.post(f"/teams/{tid}/playbook", data={"playbook": "a: [unclosed"}).status_code == 400
    r = admin.post(f"/teams/{tid}/playbook", data={"playbook": TEAM_PB.replace("\n", "\r\n")})
    assert r.status_code == 302 and store.team_playbook(tid) == TEAM_PB
    # each player: his own (add_profile gives one) on top of the team's
    page = admin.get(f"/teams/{tid}/playbook").data.decode()
    assert page.count("The team's, with his own on top") == 2 and "Use his as the team" in page and "Clear his own" in page
    # the player form says so
    form = admin.get(f"/profiles/{a}/edit").data.decode()
    assert 'id="team-pb"' in form and f"/teams/{tid}/playbook" in form and "Own playbook, on top of the team" in form
    # a teammate with access reads it, can't change it or clear anyone's own copy
    mate = make_user(app, admin, "mate")
    store.add_team_access(tid, store.user_by_name("mate").id)
    page = mate.get(f"/teams/{tid}/playbook").data.decode()
    assert "Trade every entry." in page and "readonly" in page.split('id="playbook"')[1].split(">")[0]
    assert "Clear his own" not in page and "Use his as the team" not in page
    assert mate.post(f"/teams/{tid}/playbook", data={"playbook": "x: 1"}).status_code == 403
    assert mate.post(f"/teams/{tid}/playbook", data={"what": "clear_own", "pid": a}).status_code == 403
    assert store.team_playbook(tid) == TEAM_PB and store.profile(a).playbook
    # strangers don't see it
    make_user(app, admin, "stranger")
    from helpers import login
    s = login(app, "stranger", "user-pass-123")
    assert s.get(f"/teams/{tid}/playbook").status_code == 404


def test_start_from_a_player_and_clear_copies(app):
    admin, store, me, a, b, tid = _setup(app)
    store.update_profile(a, playbook=TEAM_PB)
    assert admin.post(f"/teams/{tid}/playbook", data={"what": "from", "pid": a}).status_code == 302
    assert store.team_playbook(tid) == TEAM_PB
    page = admin.get(f"/teams/{tid}/playbook").data.decode()
    assert "His own is a copy of the team" in page
    assert admin.post(f"/teams/{tid}/playbook", data={"what": "from", "pid": 999}).status_code == 404
    r = admin.post(f"/teams/{tid}/playbook", data={"what": "clear_own", "pid": a})
    assert r.status_code == 302 and store.profile(a).playbook == "" and store.profile(b).playbook
    assert "No playbook of his own" in admin.get(f"/teams/{tid}/playbook").data.decode()
    assert admin.post(f"/teams/{tid}/playbook", data={"what": "clear_own", "pid": "x"}).status_code == 403
    # emptied: no team playbook, the players' own count again
    assert admin.post(f"/teams/{tid}/playbook", data={"playbook": "  "}).status_code == 302
    assert store.team_playbook(tid) == "" and store.playbook_team(store.profile(b)) is None


def test_the_confirm_texts_stay_out_of_the_script(app):
    """The player's name goes into data-confirm (escaped HTML), never into inline JavaScript."""
    admin, store, me, a, b, tid = _setup(app)
    store.set_team_playbook(tid, TEAM_PB)
    page = admin.get(f"/teams/{tid}/playbook").data.decode().split("<main", 1)[1].split("</main>", 1)[0]
    assert "onsubmit" not in page and 'data-confirm="Replace the team playbook with Mate\'s own?"' in page
    store.update_profile(b, name='Ma"te<b>')
    page = admin.get(f"/teams/{tid}/playbook").data.decode().split("<main", 1)[1].split("</main>", 1)[0]
    assert 'data-confirm="Replace the team playbook with Ma&#34;te&lt;b&gt;\'s own?"' in page and "<b>'s" not in page


def test_team_deleted_with_its_playbook(app):
    admin, store, me, a, b, tid = _setup(app)
    store.set_team_playbook(tid, TEAM_PB)
    assert admin.post(f"/teams/{tid}/delete").status_code == 302
    assert not store.team_playbook_path(tid).exists()


def test_german_and_version(app):
    import nexus
    admin, store, me, a, b, tid = _setup(app)
    store.set_team_playbook(tid, TEAM_PB)
    for url in (f"/teams/{tid}/playbook", f"/profiles/{a}/edit"):
        html = i18n.translate_html(admin.get(url).data.decode(), "de")
        main = html.split("<main", 1)[1].split("</main>", 1)[0]
        text = re.sub(r"<script.*?</script>|<style.*?</style>|<textarea.*?</textarea>|<code>.*?</code>|<div class=\"flash.*?</div>",
                      "", main, flags=re.S)
        left = [x.strip() for x in re.sub(r"<[^>]+>", "\n", text).splitlines()
                if x.strip() and re.search(r"\b(the|team's|his|own|player|playbook)\b", x.strip())]
        assert not left, (url, left)
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    assert all("ß" not in v for k, v in de.items() if "playbook" in k.lower())
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 30, 0)
    assert "## 5.30.0" in (ROOT / "CHANGELOG.md").read_text()
