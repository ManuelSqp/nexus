"""5.52: utility over the weeks (Progress, Ask the coach), the callouts in your comms, comms lines to that moment in
3D, and Ctrl+K finding reports, scrims, lineups and comms."""
import io
import json
from datetime import date
from pathlib import Path

from helpers import MATCH_ID, add_profile, setup_admin
from test_discord_bot import _setup

from nexus.stats import comms as cm
from nexus.stats import progress as prog
from nexus.stats import utilweek as uw
from nexus.stats.games import GameStore

ROOT = Path(__file__).parents[2]


def row(day, casts=24, rounds=24, dry=(1, 5), month=11):
    return {"match_id": f"m{month}{day}", "started_at": f"2026-{month:02d}-{day:02d}T19:00:00+00:00", "queue": "competitive",
            "map": "Ascent", "agent": "Sova", "won": 1.0, "rounds": rounds, "kills": 15, "deaths": 14, "assists": 6,
            "acs": 200.0, "source": "full", "casts": {"c": casts // 2, "q": casts // 2, "e": 0, "x": 0}, "no_util": list(dry)}


def ut(name, per):
    return {"players": [{"name": name, "per": per}, {"name": "other", "per": [[9, 9, False]]}]}


def test_from_rows_reports_trend():
    today = date(2026, 11, 30)
    rows = [row(2, 12), row(3, 12), row(16, 36), row(23, 48, dry=(0, 5)), {**row(24), "casts": None}]
    wk = uw.from_rows(rows, today=today)
    assert len(wk) == uw.WEEKS and wk[-1]["week"] == date(2026, 11, 30)
    by = {w["week"]: w for w in wk}
    assert by[date(2026, 11, 2)]["per_round"] == 0.5 and by[date(2026, 11, 2)]["games"] == 2 and by[date(2026, 11, 2)]["dry_pct"] == 20
    assert by[date(2026, 11, 23)]["per_round"] == 2.0 and by[date(2026, 11, 23)]["dry_pct"] == 0
    assert by[date(2026, 11, 9)]["per_round"] is None and by[date(2026, 11, 16)]["per_round"] == 1.5
    rp = uw.from_reports([("2026-11-17T19:00:00Z", ut("Adv1ce", [[3, 1, False], [1, 1, True], None])),
                          ("2026-11-18T19:00:00Z", ut("adv1ce", [[4, 4, False]])),
                          ("2026-11-18T20:00:00Z", ut("someone", [[4, 4, False]])), ("bad", ut("adv1ce", []))],
                         "adv1ce", today=today)
    assert rp == [{"week": date(2026, 11, 16), "matches": 2, "avg": 2.7, "pre_pct": 75, "dry_deaths": 0.5}]
    assert uw.trend([1, 1, 1, 2, 2, 2]) == "up" and uw.trend([2, 2, 2, 1, 1, 1]) == "down"
    assert uw.trend([1, 1, 1, 1]) == "same" and uw.trend([1, None, 2]) == ""
    f = uw.coach_facts(rows, [], "adv1ce")
    assert f["abilities_per_round_by_week"][0]["per_round"] == 0.5 and "from_replay_files" not in f
    assert uw.coach_facts([], [], "x") is None
    assert prog.METRICS["util_pr"][1]([row(2, 48)] * 2) == 2.0 and prog.METRICS["util_pr"][1]([row(2, 48, rounds=10)]) is None


def test_progress_page(app):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    today = date.today()
    rows = [row(d, 24 + d, month=today.month) for d in range(1, min(today.day, 25) + 1)]
    GameStore(store.profile_dir(pid) / "stats" / "games.json").save({"version": 1, "games": {r["match_id"]: r for r in rows}})
    page = c.get(f"/profiles/{pid}/progress").data.decode()
    assert 'id="utility-weeks"' in page and "Abilities per round" in page


def test_callouts():
    names = cm.callout_names({"Ascent": ["Market", "Main", "Heaven", "Spawn", "Tree"], "Bind": ["Hookah", "Main", "Heaven", "Lamps"],
                              "Haven": ["Garage", "Main", "Heaven"]})
    assert "spawn" not in names["Ascent"]
    revs = [{"status": "done", "map": "Ascent", "rounds": [{"lines": [{"text": "one in Market, one main"}, {"text": "hookah push, main main"}]}]},
            {"status": "error", "map": "Ascent", "rounds": [{"lines": [{"text": "tree"}]}]},
            {"status": "done", "map": "Bind", "rounds": [{"lines": [{"text": "lamps lamps"}]}]}]
    out = {x["map"]: x for x in cm.callout_use(revs, names)}
    a = out["Ascent"]
    assert a["reviews"] == 1 and dict(a["used"]) == {"main": 3, "market": 1}
    assert a["foreign"] == [("hookah", 1, ["Bind"])] and a["unused"] == ["tree"]
    assert dict(out["Bind"]["used"]) == {"lamps": 2}


def test_comms_page_3d_and_search(app, monkeypatch):
    c = setup_admin(app)
    store, tid, pids, _sent = _setup(app, c, monkeypatch)
    app.extensions["nexus"]["comms_transcribe"] = lambda path: [{"start": 75 + 30 * k, "end": 77 + 30 * k, "text": x}
                                                                for k, x in enumerate(["push B main now", "one down B main", "rotate"])]
    GameStore(store.profile_dir(pids[0]) / "stats" / "games.json").save({"version": 1, "games": {MATCH_ID: {**row(2), "match_id": MATCH_ID}}})
    data = {"match_id_other": MATCH_ID, "offset": "1:00", "consent": "1", "audio": (io.BytesIO(b"RIFF"), "c.wav")}
    r = c.post(f"/teams/{tid}/comms", data=data, content_type="multipart/form-data")
    view = c.get(r.headers["Location"]).data.decode()
    assert f"/replay/{MATCH_ID}?round=" in view and "&amp;t=" in view
    sec = c.get(f"/teams/{tid}/comms?q=b+main").data.decode().split('id="comms-search"', 1)[1].split("</section>", 1)[0]
    assert f"/replay/{MATCH_ID}?round=" in sec
    idx = c.get("/api/search-index").get_json()
    kinds = {x["kind"] for x in idx}
    assert "comms" in kinds and any(x["label"].endswith("search the comms") for x in idx)
    # a scrim and a lineup
    c.post(f"/teams/{tid}/scrims", data={"opponent": "Rivals", "map": "Ascent", "date": date.today().isoformat(), "us": "13", "them": "7"})
    store.add_lineup(tid, store.user_by_name("manuel").id, map="Ascent", agent="Sova", ability="Recon Bolt", title="A main dart",
                     url="https://youtu.be/x")
    idx = c.get("/api/search-index").get_json()
    assert any(x["kind"] == "scrim" and x["label"] == "vs Rivals" for x in idx)
    assert any(x["kind"] == "lineup" and x["label"] == "A main dart" for x in idx)


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Utility over the weeks", "Abilities per round", "Callouts in your comms", "From other maps:", "Never said:",
              "This moment in 3D", "From reports with a replay file"):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 52, 0)
    assert "## 5.52.0" in (ROOT / "CHANGELOG.md").read_text()
