"""5.59: your week by email (stats/weekmail.py). On Mondays from SEND_HOUR (server time) every account that ticked
"Email me my week" and has an email address gets one email through Settings › Email: per player of theirs the last 7
days against the 4 weeks before, the days practised and the streak, and the start of the coach's letter of the week.
Once per account and week (store key weekmail:<uid>:<week>); an account with nothing to tell gets none."""
from __future__ import annotations

import datetime as dt
import json
import time

from flask import flash, g, redirect, url_for

from ..stats import weekmail as wm
from . import mail


def wants(user) -> bool:
    try:
        return json.loads(user.prefs or "{}").get("week_mail") is True
    except ValueError:
        return False


def register(app, store, sr) -> None:
    ext = app.extensions["nexus"]

    def players_of(uid: int, now: dt.datetime) -> list[dict]:
        from ..assist import letter as lt
        out = []
        for p in store.profiles(uid):
            try:
                rows = sr.games(p.id).rows()
            except Exception:                               # noqa: BLE001 (no stats yet)
                rows = []
            days = {}
            streak = {}
            try:
                days = ext["practice_days"](p.id) if ext.get("practice_days") else {}
                streak = ext["practice_streak"](p.id) if ext.get("practice_streak") else {}
            except Exception:                               # noqa: BLE001
                pass
            letter = ""
            try:
                cur = lt.latest(sr.games(p.id).path.parent)
                weeks = {lt.week_of(now.timestamp()), lt.week_of((now - dt.timedelta(days=7)).timestamp())}
                if cur and cur[0] in weeks:
                    letter = (cur[1] or {}).get("letter") or ""
            except Exception:                               # noqa: BLE001
                pass
            out.append({"name": p.name, "pid": p.id, "rows": rows, "days": days, "streak": streak, "letter": letter})
        return out

    def admin_of(now: dt.datetime) -> list[str]:
        from ..stats import usage as us
        try:
            checks = ext["health_checks"]() if ext.get("health_checks") else []
        except Exception:                                   # noqa: BLE001
            checks = []
        try:
            data = json.loads(store.get("usage_counts") or "{}")
            days = [(now.date() - dt.timedelta(days=i)).isoformat() for i in range(7)]
            top = [r["feature"] for r in us.table(data, days)[:5]]
        except (ValueError, KeyError):
            top = []
        users = [u for u in store.users() if not u.disabled]
        counts = {"users": len(users), "teams": len(store.all_teams()),
                  "players": sum(len(store.profiles(u.id)) for u in users), "top": top}
        return [wm.admin_text(checks, counts, store.get("site_url") or "")]

    def teams_of(uid: int, now: dt.datetime) -> list[str]:
        """5.68: the captain's weekly email: a part per team this account owns."""
        out = []
        for t in store.teams_for_user(uid):
            if t.owner_id != uid:
                continue
            members = []
            for m in t.member_list:
                p = store.profile(m["pid"])
                if p is None:
                    continue
                try:
                    rows = sr.games(p.id).rows()
                except Exception:                           # noqa: BLE001
                    rows = []
                days = ext["practice_days"](p.id) if ext.get("practice_days") else {}
                members.append({"name": p.name, "rows": rows, "days": days})
            try:
                goals = len(json.loads((sr.team_dir(t.id) / "goals.json").read_text()))
            except (OSError, ValueError):
                goals = 0
            txt = wm.team_text({"name": t.name, "tid": t.id, "members": members, "goals": goals}, now, store.get("site_url") or "")
            if txt:
                out.append(txt)
        return out

    def mail_for(u, now: dt.datetime) -> tuple[str, str] | None:
        extra = teams_of(u.id, now) + (admin_of(now) if u.is_admin else [])          # 5.77: the server's week for admins
        m = wm.week_text(u.label, players_of(u.id, now), now, store.get("site_url") or "", extra)
        lang = u.ui.get("lang", "en") if m else "en"
        if m and lang != "en":                              # in the account's language, line by line
            from ..i18n import tr
            m = (tr(m[0], lang), tr(m[1], lang))
        return m

    def tick(now: dt.datetime | None = None) -> list[int]:
        """Mondays from SEND_HOUR: the week's email to everyone who asked for it (once a week)."""
        now = now or dt.datetime.now().astimezone()
        if now.weekday() != wm.SEND_DAY or now.hour < wm.SEND_HOUR or not mail.configured(store):
            return []
        from ..stats.weekly import week_id
        wk = week_id(now)
        sent = []
        for u in store.users():
            if u.disabled or not u.email or not wants(u):
                continue
            key = f"weekmail:{u.id}:{wk}"
            if store.get(key):
                continue
            store.set(key, str(int(time.time())))
            try:
                m = mail_for(u, now)
                if m:
                    mail.send(store, u.email, *m)
                    sent.append(u.id)
            except Exception as e:                          # noqa: BLE001 (one account never stops the others)
                app.logger.warning("week mail for %s: %s", u.id, mail.describe(e))
        return sent
    ext.setdefault("ticks", []).append(tick)
    ext["week_mail_tick"] = tick

    @app.post("/account/week-mail/test")
    def week_mail_test():
        """Send this week's email now, to check how it looks."""
        if not g.user.email or not mail.configured(store):
            flash("It needs an email address here and a mail server (Settings › Email, by the admin).", "error")
            return redirect(url_for("account"))
        m = mail_for(g.user, dt.datetime.now().astimezone())
        if m is None:
            flash("Nothing to tell yet: no games and no practice in the last 7 days.", "ok")
            return redirect(url_for("account"))
        try:
            mail.send(store, g.user.email, *m)
            flash(f"Sent to {g.user.email}.", "ok")
        except Exception as e:                              # noqa: BLE001
            flash(f"Couldn't send it: {mail.describe(e)}", "error")
        return redirect(url_for("account"))
