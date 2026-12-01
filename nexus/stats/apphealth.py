"""5.00: what the Nexus app on a PC reports about itself, and the recording checklist built from it.

The app sends a short status every time it checks (every few minutes): its version, which folders it found,
whether ffmpeg works, the last session recording it saw and the last match it uploaded. Nothing else of the
PC is sent. From that the checklist says what's fine and what to fix before the next match, and the team page
shows one line per player ("running · 5.0.0 · recording ok").
"""
from __future__ import annotations

import time

SEEN_OK_S = 30 * 60              # the app checks every 5 min; quiet for longer = closed or the PC is off
SEEN_GONE_S = 3 * 86400
NO_RECORDING_S = 14 * 86400      # no session recording for this long: Medal isn't recording the whole session
NO_UPLOAD_S = 7 * 86400
MEDAL_BIG_GB = 200.0
KEEP_CHOICES = (0, 3, 7, 14, 30)  # the app's "delete Medal recordings after … days" choices (0 = never)

_BOOLS = ("medal_ok", "demos_ok", "kovaaks_ok", "ffmpeg_ok", "upload_matches", "send_replays", "notify")
_INTS = ("waiting", "skipped", "uploaded", "replays_sent", "medal_keep_days", "player_id", "medal_files")


def version_tuple(v: str) -> tuple[int, ...]:
    out = []
    for p in str(v or "").split(".")[:4]:
        digits = "".join(c for c in p if c.isdigit())
        out.append(int(digits) if digits else 0)
    return tuple(out) or (0,)


def _num(x, lo: float, hi: float, cast=int):
    try:
        v = cast(x)
    except (TypeError, ValueError):
        return cast(0)
    return min(hi, max(lo, v))


def clean(b: dict) -> dict:
    """Only the fields the checklist uses, with their types and lengths checked."""
    b = b if isinstance(b, dict) else {}
    out = {"version": str(b.get("version") or "")[:20]}
    for k in _BOOLS:
        out[k] = bool(b.get(k))
    for k in _INTS:
        out[k] = _num(b.get(k), 0, 10 ** 6)
    out["medal_gb"] = round(_num(b.get("medal_gb"), 0, 10 ** 5, float), 1)
    out["last_skip"] = str(b.get("last_skip") or "")[:160]
    for k in ("last_recording", "last_upload"):
        v = b.get(k) if isinstance(b.get(k), dict) else None
        out[k] = {"name": str(v.get("name") or "")[:120], "at": _num(v.get("at"), 0, 10 ** 10, float)} if v else None
    return out


def _ago(s: float) -> str:
    s = max(0, int(s))
    if s < 3600:
        return f"{max(1, s // 60)} min ago"
    if s < 86400:
        return f"{s // 3600} h ago"
    return f"{s // 86400} days ago" if s >= 2 * 86400 else "yesterday"


def checklist(st: dict | None, server_version: str, now: float | None = None) -> list[dict]:
    """What's fine and what to fix: [{key, state: ok|warn|bad, title, fix}]. st: the newest status of one PC
    (clean() + "at": when it was sent)."""
    now = now or time.time()
    items: list[dict] = []

    def add(key, state, title, fix=""):
        items.append({"key": key, "state": state, "title": title, "fix": fix})

    if not st:
        add("app", "bad", "The Nexus app hasn't reported from any PC",
            "Install the app on the PC you play on, log in and pick your player (This PC).")
        return items
    gone = now - float(st.get("at") or 0)
    if gone <= SEEN_OK_S:
        add("app", "ok", "The app is running")
    else:
        add("app", "bad" if gone > SEEN_GONE_S else "warn", f"The app was last seen {_ago(gone)}",
            "Start it before you play (This PC › App: Start with Windows keeps it running in the tray).")
    if st.get("version") and version_tuple(st["version"]) < version_tuple(server_version):
        add("version", "warn", f"The app is version {st['version']}, Nexus is {server_version}",
            "Update it: This PC › Check for updates.")
    else:
        add("version", "ok", "The app is up to date")
    if not st.get("upload_matches"):
        add("upload", "bad", "Uploading matches is switched off", "This PC › Medal: switch on \"Cut my matches out and upload them\".")
        return items
    add("upload", "ok", "Uploading matches is on")
    if not st.get("medal_ok"):
        add("medal", "bad", "Medal's recordings folder isn't set or wasn't found",
            "This PC › Medal › Change: pick the folder where Medal saves MedalTVValorant….mp4.")
    else:
        add("medal", "ok", "Medal's recordings folder was found")
    if not st.get("ffmpeg_ok"):
        add("ffmpeg", "bad", "The app can't cut videos (ffmpeg is missing)", "Install the app again from the download page.")
    rec = st.get("last_recording")
    if st.get("medal_ok"):
        if not rec or now - rec["at"] > NO_RECORDING_S:
            add("session", "warn", "No full session recording in the last 14 days",
                "In Medal, record the whole VALORANT session (not only clips), so every match is on the video.")
        else:
            add("session", "ok", f"Last session recording {_ago(now - rec['at'])}")
    if st.get("skipped") and st.get("last_skip"):
        add("skipped", "warn", f"{st['skipped']} recording{'s' if st['skipped'] != 1 else ''} couldn't be used: {st['last_skip']}",
            "Don't pause Medal during a match, and keep the PC's clock synced (Windows › Time › Sync now).")
    up = st.get("last_upload")
    if up and now - up["at"] <= NO_UPLOAD_S:
        add("uploaded", "ok", f"Last match uploaded {_ago(now - up['at'])}" + (f" ({up['name']})" if up.get("name") else ""))
    elif st.get("medal_ok"):
        add("uploaded", "warn", "No match uploaded in the last 7 days",
            "Play with Medal recording and the app running; a match is cut out once Riot has its data (a few minutes after).")
    if st.get("medal_gb", 0) >= MEDAL_BIG_GB and not st.get("medal_keep_days"):
        add("disk", "warn", f"Medal's folder holds {st['medal_gb']:.0f} GB",
            "This PC › Medal: let the app delete session recordings a few days after the matches were uploaded.")
    if st.get("send_replays") and not st.get("demos_ok"):
        add("replays", "warn", "VALORANT's replay folder wasn't found", "This PC › Replay files › Change (VALORANT › Saved › Demos).")
    return items


def summary(items: list[dict]) -> str:
    """ok | warn | bad: the worst state on the list."""
    states = {i["state"] for i in items}
    return "bad" if "bad" in states else ("warn" if "warn" in states else "ok")


def newest(statuses: dict) -> dict | None:
    """The status of the PC that reported last ({device id: status})."""
    vals = [v for v in (statuses or {}).values() if isinstance(v, dict)]
    return max(vals, key=lambda v: float(v.get("at") or 0)) if vals else None


def team_line(st: dict | None, server_version: str, now: float | None = None) -> dict:
    """One player's line on the team page: {state, text}."""
    now = now or time.time()
    if not st:
        return {"state": "off", "text": "No app"}
    items = checklist(st, server_version, now)
    gone = now - float(st.get("at") or 0)
    parts = ["running" if gone <= SEEN_OK_S else f"last seen {_ago(gone)}"]
    if st.get("version"):
        parts.append(st["version"])
    bad = [i for i in items if i["state"] != "ok" and i["key"] not in ("app", "version")]
    parts.append("recording ok" if not bad else bad[0]["title"][:1].lower() + bad[0]["title"][1:])
    return {"state": summary(items), "text": " · ".join(parts)}
