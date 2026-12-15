"""5.111: the last session's card."""
from datetime import datetime, timedelta, timezone

from nexus.stats import power, sessions


def g(i, won, pts, start, peer=50):
    lo, hi = power.LOW, power.HIGH
    t = (start + timedelta(minutes=40 * i)).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return {"match_id": f"m{i}", "queue": "competitive", "started_at": t, "won": 1.0 if won else 0.0, "map": "Bind",
            "agent": "Jett", "kills": 10 + i, "deaths": 10, "assists": 3, "length_s": 35 * 60,
            "power": {"score": lo + (hi - lo) * pts / 100, "rounds": 20}, "peers": [[15] + [0] * 9 + [peer]] * 9}


def test_last_session():
    start = datetime(2026, 12, 15, 19, 0).astimezone()
    old = [g(i, True, 50, start - timedelta(days=2)) for i in range(3)]
    tonight = [g(0, True, 60, start), g(1, False, 55, start), g(2, False, 40, start), g(3, True, 45, start),
               g(4, False, 58, start), g(5, False, 42, start), g(6, False, 40, start)]
    for i, r in enumerate(tonight):
        r["match_id"] = f"t{i}"
    rank = [{"match_id": f"t{i}", "change": c, "date": r["started_at"], "pts": 0} for i, (r, c) in
            enumerate(zip(tonight, [18, -16, -17, 19, -15, -18, -16]))]
    s = sessions.last_session(old + tonight, rank, now=start + timedelta(hours=6))
    assert s["games"] == 7 and (s["wins"], s["losses"]) == (2, 5) and s["rr"] == -45
    assert s["best"]["match_id"] == "t0" and s["worst"]["rating"] == min(x["rating"] for x in [s["best"], s["worst"]])
    assert any("ended on 3 losses in a row" in line for line in s["lines"])
    assert any("After a loss you played worse" in line for line in s["lines"])
    assert any("second half was weaker" in line for line in s["lines"])
    assert s["ago_h"] < 3 and s["start"] == "19:00"
    assert sessions.last_session([]) is None


def test_home_shows_it_and_the_forecast(app):
    from helpers import add_profile, setup_admin
    c = setup_admin(app)
    pid = add_profile(c)
    start = datetime.now().astimezone() - timedelta(hours=4)
    rows = {f"t{i}": dict(g(i, i % 2 == 0, 55, start), match_id=f"t{i}", score="13-9", rounds=22, acs=200.0,
                         source="stored") for i in range(4)}
    app.extensions["nexus"]["stats"].games(pid).save({"version": 1, "updated": "", "puuid": "", "games": rows})
    page = c.get("/").data.decode()
    assert 'id="last-session"' in page and "<b>2–2</b>" in page and "Next time: warm up on Today" in page
