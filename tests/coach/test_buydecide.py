"""5.126: buy decisions with real numbers."""
import json
from types import SimpleNamespace as NS

from nexus.stats import buydecide as bd


def _match(rounds, tier="Diamond 2", mid="m1"):
    """rounds: [(winner, {team: (loadout, remaining)})], 5 players a team, A attacks the first half."""
    players = {f"{t}{i}": NS(team=t, tier=tier) for t in "AB" for i in range(5)}
    rs = []
    for i, (win, money) in enumerate(rounds):
        stats = {p: NS(team=pl.team, loadout_value=money[pl.team][0], remaining=money[pl.team][1]) for p, pl in players.items()}
        att = "A" if i < 12 else "B"
        rs.append(NS(index=i, winning_team=win, stats=stats, side_of=lambda team, att=att: "attack" if team == att else "defense"))
    return NS(match_id=mid, teams=["A", "B"], players=players, rounds=rs, map_name="Bind", team_of=lambda p: p[0])


def test_decisions_skip_pistols_and_link_the_next_round():
    full, eco, force = (4200, 400), (800, 1400), (2600, 200)
    m = _match([("A", {"A": (800, 0), "B": (800, 0)}), ("B", {"A": force, "B": eco}), ("A", {"A": eco, "B": full}),
                ("A", {"A": full, "B": force})])
    ds = bd.decisions(m)
    assert [d["round"] for d in ds if d["team"] == "A"] == [1, 2, 3]                     # no pistol
    a1 = next(d for d in ds if d["team"] == "A" and d["round"] == 1)
    assert a1["choice"] == "force" and a1["won"] == 0 and a1["next_won"] == 1 and a1["state"] == "2000–2900"
    assert next(d for d in ds if d["team"] == "A" and d["round"] == 3)["next_won"] is None  # the last round
    assert bd.bucket(1999) == "under 2000" and bd.bucket(3900) == "3900–5000" and bd.bucket(9000) == "5000+"


def test_learn_grid_and_marks(tmp_path):
    (tmp_path / "matches").mkdir()
    matches = {}
    eco, force = (800, 1500), (2400, 300)            # both with about 2300-2700 to spend
    # in this spot saving wins the next round far more often than forcing does
    for n in range(60):
        rounds = [("A", {"A": (800, 0), "B": (800, 0)})]
        for _ in range(6):
            rounds += [("B", {"A": force, "B": (4000, 500)}), ("B", {"A": (900, 1600), "B": (4000, 500)})]   # force, then broke
            rounds += [("B", {"A": eco, "B": (4000, 500)}), ("A", {"A": (4100, 300), "B": (4000, 500)})]     # save, then full
        matches[f"m{n}"] = _match(rounds, mid=f"m{n}")
        (tmp_path / "matches" / f"m{n}.json").write_text("{}")
    t = bd.learn(tmp_path, lambda f: matches[f.stem])
    assert len(t["ids"]) == 60
    ranks = {"Diamond", "Platinum", "Ascendant", ""}
    f = bd.numbers(t, ranks, "attack", "2000–2900", "force")
    e = bd.numbers(t, ranks, "attack", "2000–2900", "eco")
    assert f["n"] >= bd.MIN_N and e["value"] > f["value"] and f["next"] == 0.0
    row = next(r for r in bd.grid(t, ranks)["attack"] if r["state"] == "2000–2900")
    assert row["best"] == "eco"
    marks = bd.match_marks(matches["m0"], "A0", t, ranks)
    forces = [m for m in marks if m["choice"] == "force"]
    assert forces and all(m["verdict"] == "bad" and m["best"] == "eco" for m in forces)
    assert "Force with about 2700 each: 0% won this round, 0% the next; save wins" in bd.line(forces[0])
    assert bd.numbers(t, {"Iron"}, "attack", "2000–2900", "force")["n"] == 0             # other ranks don't count
    s = bd.summary(marks)
    assert s["bad"] == len(forces) and s["lost"] > 0
    assert bd.learn(tmp_path, lambda f: 1 / 0, t)["ids"] == t["ids"]                     # nothing new to count


def test_page_and_report_box(app, monkeypatch, synthetic):
    import shutil
    from helpers import add_profile, setup_admin
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    assert "Nothing learned yet" in c.get(f"/profiles/{pid}/buys").data.decode()
    cache = store.data_dir / "cache"
    cache.mkdir(exist_ok=True)
    (cache / bd.FILE).write_text(json.dumps({"v": bd.VERSION, "ids": ["x"], "at": 0, "counts": {
        "|attack|2000–2900|eco": [100, 40, 90, 60], "|attack|2000–2900|force": [100, 35, 90, 20],
        "|attack|3900–5000|full": [100, 55, 90, 50]}}))
    page = c.get(f"/profiles/{pid}/buys").data.decode()
    assert "On attack: what each buy wins" in page and "1.07" in page and 'class="best"' in page
    assert 'aria-label="Round review"' in page and ">Buys<" in page
    # the report box: a done job on a cached match whose team bought badly
    m = _match([("A", {"A": (800, 0), "B": (800, 0)}), ("B", {"A": (2400, 300), "B": (4000, 500)}),
                ("B", {"A": (900, 1600), "B": (4000, 500)})])
    monkeypatch.setattr("nexus.pipeline.load_match_from_file", lambda f: m)
    sr = app.extensions["nexus"]["stats"]
    g = sr.games(pid)
    d = g.load()
    d["puuid"] = "A0"
    g.save(d)
    (cache / "matches").mkdir(exist_ok=True)
    (cache / "matches" / "mx.json").write_text("{}")
    html = store.data_dir / "r.html"
    html.write_text("<html><body><h1>Report</h1></body></html>")
    store.create_job("jb", pid, "mx", "full", map_name="Bind")
    store.update_job("jb", status="done", html_path=str(html))
    shutil.rmtree(cache / "ghosts", ignore_errors=True)
    rep = c.get("/jobs/jb/report").data.decode()
    assert 'id="vc-buys"' in rep and ">bad<" in rep and "Round 2" in rep and f"/profiles/{pid}/buys" in rep
