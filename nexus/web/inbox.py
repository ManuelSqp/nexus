"""4.92: the bell. Every notification Nexus sends (push.send: reports, match day, practice, warm-up, the team's
reminders) is also kept here per person, whether or not a device has push on. The page shows the newest 50; the
count next to the bell is the unread ones. The Nexus app for Windows can't do Web Push (it's a WebView2 window), so
it asks /api/companion/inbox every minute and shows new ones as Windows notifications."""
from __future__ import annotations

from flask import g, jsonify, redirect, render_template, request, url_for


def safe_url(u: str) -> str:
    """Only links inside Nexus ("/teams/3/…"); anything else becomes the home page."""
    u = str(u or "")
    return u if u.startswith("/") and not u.startswith("//") and "\\" not in u else "/"


def register(app, store) -> None:
    def items(after: int = 0, limit: int = 50) -> list[dict]:
        out = []
        for x in store.inbox(g.user.id, limit=limit, after=after):
            out.append({"id": x["id"], "title": x["title"], "body": x["body"], "url": safe_url(x["url"]),
                        "kind": x["kind"], "at": x["created_at"], "read": bool(x["read_at"])})
        return out

    @app.get("/inbox")
    def inbox_page():
        rows = items()
        resp = render_template("inbox.html", rows=rows)
        store.inbox_read(g.user.id)                         # seen: the count goes back to 0
        return resp

    @app.post("/inbox/read")
    def inbox_read_all():
        store.inbox_read(g.user.id)
        return redirect(url_for("inbox_page"))

    @app.get("/inbox/<int:nid>")
    def inbox_open(nid: int):
        x = next((r for r in store.inbox(g.user.id, limit=200) if r["id"] == nid), None)
        if x is None:
            return redirect(url_for("inbox_page"))
        if not x["read_at"]:
            store.inbox_read(g.user.id, nid)
        return redirect(safe_url(x["url"]))

    @app.get("/api/inbox")
    def inbox_api():
        """{unread, items: the newest ones after ?after=} for the bell's count on open pages."""
        try:
            after = max(0, int(request.args.get("after", 0)))
        except ValueError:
            after = 0
        return jsonify(unread=store.inbox_unread(g.user.id), items=items(after, 10))

    @app.get("/api/companion/inbox")
    def companion_inbox():
        """The Nexus app: new notifications after ?after= (its last seen id), oldest first, with full links."""
        try:
            after = max(0, int(request.args.get("after", 0)))
        except ValueError:
            after = 0
        new = list(reversed(items(after, 20)))
        site = (store.get("site_url") or request.host_url).rstrip("/")
        for x in new:
            x["link"] = site + x["url"]
        latest = store.inbox(g.user.id, limit=1)
        return jsonify(items=new, latest=latest[0]["id"] if latest else 0, unread=store.inbox_unread(g.user.id))
