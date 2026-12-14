"""How the coach works, picked per report (Quick / Complete), and Run again with the other one."""
from helpers import MATCH_ID, add_profile, setup_admin, wait_job

from nexus import pipeline


def test_engine_per_report(app, monkeypatch):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    seen = []
    real = pipeline.run

    def run(cfg, req, log):
        seen.append(cfg.coach.engine)
        return real(cfg, req, log)
    monkeypatch.setattr(pipeline, "run", run)
    page = c.get(f"/profiles/{pid}/coach/{MATCH_ID}").data.decode()
    assert 'name="engine"' in page and "(setting)" not in page           # two options, no duplicate
    assert '<option value="rounds" selected>' in page                       # the setting is preselected
    store.set("coach_engine", "findings")
    quick = c.get(f"/profiles/{pid}/coach/{MATCH_ID}").data.decode()
    assert '<option value="findings" selected>' in quick and '<option value="rounds">' in quick
    store.set("coach_engine", "rounds")
    assert page.index("Complete: everything") < page.index("Quick: the main issues")   # Complete first
    r = c.post(f"/profiles/{pid}/coach/{MATCH_ID}",
               data={"mode": "player", "vod": "", "no_llm": "1", "no_minimap": "1", "engine": "findings"})
    jid = r.headers["Location"].split("/")[-1]
    assert store.job(jid).opts["engine"] == "findings"
    assert wait_job(c, jid)["status"] == "done" and seen[-1] == "findings"
    job_page = c.get(f"/jobs/{jid}").data.decode()
    assert "Run again complete" in job_page
    c.post(f"/jobs/{jid}/retry", data={"engine": "rounds"})
    assert store.job(jid).opts["engine"] == "rounds"
    assert wait_job(c, jid)["status"] == "done" and seen[-1] == "rounds"
    assert "Run again quick" in c.get(f"/jobs/{jid}").data.decode()
    c.post(f"/jobs/{jid}/retry")                                     # plain Run again keeps the choice
    assert store.job(jid).opts["engine"] == "rounds"
    wait_job(c, jid)
    r = c.post(f"/profiles/{pid}/coach/{MATCH_ID}", data={"mode": "player", "vod": "", "no_llm": "1", "no_minimap": "1",
                                                          "engine": "bogus"})
    assert store.job(r.headers["Location"].split("/")[-1]).opts["engine"] == ""
