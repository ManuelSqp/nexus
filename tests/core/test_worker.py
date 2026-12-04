"""5.10: `nexus worker`: with NEXUS_WORKER=external the site only queues jobs; the worker runs them, keeps the
scheduler, checks in, and lets a running job finish when it stops."""
import threading
import time

from helpers import prepare_data

from nexus.web import create_app
from nexus.web import worker as wk
from nexus.web.jobs import JobRunner
from nexus.web.store import now


def _job(store, jid="job-1"):
    pid = store.create_profile(store.create_user("w", "worker-pass-1"), "adv1ce", "LFT", "eu", "pc", "both", "English", "")
    store.create_job(jid, pid, "synthetic-match-0001", "both")
    return jid


def test_external_mode_and_worker(tmp_path, synthetic, monkeypatch):
    data = tmp_path / "data"
    prepare_data(data, synthetic)
    monkeypatch.setenv("NEXUS_WORKER", "external")
    assert wk.external()
    web = create_app(data)
    ext = web.extensions["nexus"]
    store = ext["store"]
    assert ext["worker_elsewhere"] and ext["runner"].passive
    jid = _job(store)
    assert ext["runner"].submit(jid) is None and store.job(jid).status == "queued"     # left for the worker
    checks = {c["key"]: c for c in ext["health_checks"]()}
    assert checks["ticks"]["state"] == "bad" and "worker isn't running" in checks["ticks"]["title"]

    ran, slow_started, release = [], threading.Event(), threading.Event()

    def fake_run(self, job_id):
        if not self.store.claim_job(job_id):
            return
        ran.append(job_id)
        if job_id == "job-2":                          # a long job: the stop waits for it
            slow_started.set()
            release.wait(10)
        self.store.update_job(job_id, status="done", finished_at=now())

    monkeypatch.setattr(JobRunner, "_run", fake_run)
    stop = threading.Event()
    t = threading.Thread(target=wk.run, args=(data,), kwargs={"stop": stop, "poll_s": 0.1}, daemon=True)
    t.start()
    for _ in range(100):
        if store.job(jid).status == "done":
            break
        time.sleep(0.1)
    assert store.job(jid).status == "done" and ran == [jid]
    assert wk.seen_ago(store) is not None and wk.seen_ago(store) < 5
    checks = {c["key"]: c for c in ext["health_checks"]()}
    assert checks["ticks"]["state"] == "ok"
    # "run again": the same id queued once more is picked up again
    store.update_job(jid, status="queued")
    for _ in range(100):
        if ran.count(jid) == 2:
            break
        time.sleep(0.1)
    assert ran.count(jid) == 2
    # stopping waits for the running job
    store.create_job("job-2", store.job(jid).profile_id, "synthetic-match-0001", "both")
    assert slow_started.wait(10)
    stop.set()
    time.sleep(0.5)
    assert t.is_alive()                                 # still finishing job-2
    release.set()
    t.join(10)
    assert not t.is_alive() and store.job("job-2").status == "done"


def test_worker_restart_marks_interrupted_jobs(tmp_path, synthetic, monkeypatch):
    data = tmp_path / "data"
    prepare_data(data, synthetic)
    monkeypatch.delenv("NEXUS_WORKER", raising=False)
    app = create_app(data, start_workers=False)
    store = app.extensions["nexus"]["store"]
    assert not app.extensions["nexus"]["worker_elsewhere"] and not app.extensions["nexus"]["runner"].passive
    jid = _job(store)
    store.claim_job(jid)
    stop = threading.Event()
    stop.set()                                          # start and stop right away
    monkeypatch.setattr(JobRunner, "_run", lambda self, job_id: None)
    wk.run(data, stop=stop, poll_s=0.05)
    j = store.job(jid)
    assert j.status == "error" and "restart of the worker" in j.error


def test_cli_has_worker():
    import pytest

    from nexus import cli
    with pytest.raises(SystemExit):
        cli.main(["worker", "--help"])
