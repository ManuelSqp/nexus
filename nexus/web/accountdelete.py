"""Delete your own Nexus account (5.24): Account › Delete my account.

What goes: the account and everything that's only yours. Your players with their stats, reports, clips, notes and
practice files; your uploads and the clips the Nexus app sent; your aim trainer, keys and sandbox; your conversations
with the coach (on any player); your passkeys, devices, push subscriptions, notifications and reset links; your access
to other people's teams. Teams you own go too, unless you give each one that other people use to one of them: it
then keeps its players (they move to the new owner's account), plans and history.

What stays: the replay files (one per match, shared by everyone who played it), what you wrote in other people's
teams (notes, strats, lineups: without your name), and the security log's lines (kept half a year for the admins).

It takes your username typed out, your password and, with two-factor login, a code. It's refused while a report of
yours is being made or your stats are being updated (5.24.1), and for the last admin (the server would have none).
Admins delete other accounts the same way (Users › Delete), there without the team choice: their teams go with them."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from flask import flash, g, redirect, render_template, request, session, url_for

from .. import docstore
from . import twofactor
from .security import record


def blockers(store, user, stats=None) -> list[str]:
    """Why this account can't be deleted right now (empty: it can). 5.24.1: stats (the StatsRunner): also not while
    a stats sync, tips or Premier update of theirs is running (it would write files after the deletion)."""
    out = []
    if user.is_admin and not user.disabled and store.admin_count() <= 1:
        out.append("You're the only admin. Make someone else admin first (Users), or this server would have none.")
    if any(j.status == "running" for p in store.profiles(user.id) for j in store.jobs(p.id, 1000)):
        out.append("A report of yours is being made right now. Try again when it's done.")
    if stats is not None and stats.busy_for([p.id for p in store.profiles(user.id)], [t.id for t in store.teams(user.id)]):
        out.append("Your stats are being updated right now. Try again in a minute.")
    return out


def shared_teams(store, uid: int) -> list[dict]:
    """Teams this account owns that other accounts use: [{team, people: [User]}]."""
    out = []
    for t in store.teams(uid):
        people = [u for u in store.team_access(t.id) if u.id != uid]
        if people:
            out.append({"team": t, "people": people})
    return out


def drop_team_files(store, tid: int) -> None:
    """A team's own folder (data/teams/<id>) and its documents."""
    d = Path(store.data_dir) / "teams" / str(int(tid))
    shutil.rmtree(d, ignore_errors=True)
    docstore.delete_under(d)


def wipe(store, runner, uid: int, give: dict[int, int] | None = None) -> dict:
    """Deletes the account `uid` and its data (see the top). give: {team id: account id} for teams that go to
    someone else first. -> what was deleted (counts)."""
    data = Path(store.data_dir)
    give = give or {}
    done = {"players": 0, "reports": 0, "teams": 0, "given": 0}
    for t in store.teams(uid):
        to = give.get(t.id)
        if to and to != uid and store.user(to) is not None:
            store.give_team(t.id, to)
            done["given"] += 1
    for t in store.teams(uid):                           # the rest go with the account
        drop_team_files(store, t.id)
        store.delete_team(t.id)
        done["teams"] += 1
    for t in store.teams_for_user(uid):                  # other people's teams: no "plays as" you any more
        members = t.member_list
        if any(m.get("user_id") == uid for m in members):
            store.update_team(t.id, members=[{k: v for k, v in m.items() if not (k == "user_id" and v == uid)} for m in members])
    for p in store.profiles(uid):
        for j in store.jobs(p.id, 100_000):
            runner.delete(j.id)
            done["reports"] += 1
        shutil.rmtree(store.profile_dir(p.id), ignore_errors=True)
        docstore.delete_under(store.profile_dir(p.id))
        done["players"] += 1
    shutil.rmtree(store.upload_dir(uid), ignore_errors=True)
    shutil.rmtree(data / "companion" / str(int(uid)), ignore_errors=True)          # the Nexus app's clips
    for f in (data / "aim" / f"user-{int(uid)}.json", data / "sandbox" / f"user-{int(uid)}.json",
              data / "aim" / f"keys-{int(uid)}.json"):
        docstore.delete(f)
    for f in (data / "profiles").glob(f"*/stats/ask-u{int(uid)}.json"):           # the coach chats, on any player
        docstore.delete(f)
    from ..stats import myspots
    myspots.unshare(data, uid=uid)                                                  # 5.25: spot codes
    from ..stats import routinecodes
    routinecodes.unshare(store.data_dir, uid)              # 5.36: their routines' codes
    store.delete_user(uid)
    return done


def register(app, store, runner) -> None:
    stats = app.extensions.get("nexus", {}).get("stats")

    @app.route("/account/delete", methods=["GET", "POST"])
    def account_delete():
        u = store.user(g.user.id)
        stop = blockers(store, u, stats)
        shared = shared_teams(store, u.id)
        alone = [t for t in store.teams(u.id) if t.id not in {s["team"].id for s in shared}]
        if request.method == "POST" and not stop:
            f = request.form
            err = ""
            if f.get("confirm", "").strip() != u.username:
                err = "Type your username exactly as shown to confirm."
            elif not twofactor.take(u.id):                   # 5.160.1: counted before the check
                err = "Too many wrong tries. Try again in 15 minutes."
            elif store.verify_login(u.username, f.get("password", "")) is None:
                err = "Your password is wrong."
            elif u.two_factor and not twofactor.check_code(store, u, f.get("code", "")):
                err = "That code didn't work."
            else:
                twofactor.right(u.id)
            if err:
                record(store, "delete_failed", u)
                flash(err, "error")
                return redirect(url_for("account_delete"))
            give = {}
            for s in shared:
                v = f.get(f"give_{s['team'].id}", "")
                if v.isdigit() and int(v) in {p.id for p in s["people"]}:
                    give[s["team"].id] = int(v)
            record(store, "account_deleted", u, detail=json.dumps({"gave_teams": len(give)}))
            wipe(store, runner, u.id, give)
            session.clear()
            flash("Your account and its data are deleted. Bye!", "ok")
            return redirect(url_for("login"))
        return render_template("account_delete.html", u=u, stop=stop, shared=shared, alone=alone,
                               players=store.profiles(u.id), memberships=[t for t in store.teams_for_user(u.id)
                                                                          if t.owner_id != u.id])
