"""5.10: `nexus worker`, the coaching jobs and the scheduled work in their own process.

With `NEXUS_WORKER=external` in the web app's environment, the site only puts jobs in the queue (the jobs table) and
leaves the rest to this process: it takes queued jobs, runs the scheduler (weekly letters, nightly syncs, reminders,
backups, the Discord ticks) and, on a stop, lets a running coaching job finish first. Restarting the site (an update,
a settings change) then never kills a coaching run.

Without the variable everything runs inside the web app as before, so one process is still enough."""
from __future__ import annotations

import os
import signal
import threading
import time
from pathlib import Path

POLL_S = 2.0
HEARTBEAT_KEY = "worker_seen"


def external() -> bool:
    """The web app leaves jobs and the scheduler to `nexus worker`."""
    return os.environ.get("NEXUS_WORKER", "").strip().lower() == "external"


def seen_ago(store) -> float | None:
    """Seconds since the worker last checked in (None: never)."""
    try:
        return max(0.0, time.time() - float(store.get(HEARTBEAT_KEY) or 0)) if store.get(HEARTBEAT_KEY) else None
    except ValueError:
        return None


def run(data_dir: Path, config_seed: Path | None = None, stop: threading.Event | None = None,
        poll_s: float = POLL_S) -> None:
    """Run until stopped (SIGTERM / SIGINT, or `stop` set). A running coaching job finishes first."""
    from . import create_app
    from .store import now
    app = create_app(data_dir, config_seed=config_seed, start_workers=False)
    ext = app.extensions["nexus"]
    store, runner = ext["store"], ext["runner"]
    runner.passive = False                      # this process runs the jobs, whatever the environment says
    stop = stop or threading.Event()
    if threading.current_thread() is threading.main_thread():
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: stop.set())
    pending: dict = {}                          # job id -> its future in the pool (a job "run again" comes back)
    for j in store.jobs_with_status("running"):
        store.update_job(j.id, status="error", error="Interrupted by a restart of the worker", finished_at=now())
    ext["start_background"]()
    print(f"Nexus worker: running jobs from {data_dir} ({runner.workers} at a time)", flush=True)
    while not stop.is_set():
        store.set(HEARTBEAT_KEY, f"{time.time():.0f}")
        for j in store.jobs_with_status("queued"):
            f = pending.get(j.id)
            if f is None or f.done():
                pending[j.id] = runner.submit(j.id)
        for k in [k for k, f in pending.items() if f.done()]:
            pending.pop(k, None)
        stop.wait(poll_s)
    print("Nexus worker: stopping, letting a running job finish…", flush=True)
    stats = ext.get("stats")
    if stats is not None and getattr(stats, "_stop", None) is not None:
        stats._stop.set()
    runner.ex.shutdown(wait=True, cancel_futures=True)     # queued ones stay queued for the next start
