"""5.36: share an aim routine with a code: Share on one of your routines gives ABCD-EFGH; a friend types it under A
routine from a friend and gets a copy in their routines. Sharing again updates the code's copy; Stop sharing ends it;
deleting the account drops its codes."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from helpers import add_profile, make_user, setup_admin  # noqa: E402

from nexus import i18n  # noqa: E402
from nexus.stats import routinecodes as rc  # noqa: E402

ROOT = Path(__file__).parents[2]
ROUTINE = {"action": "add", "name": "Tuesday flicks", "kind": "steps", "minutes": "12", "steps": "Range: 50 bots, hard",
           "focus": ["flicks"], "scope": "me"}


def _mine(store, uid):
    from nexus import docstore
    return docstore.read(store.data_dir / "aim" / f"user-{uid}.json", {})["routines"]


def test_share_and_copy(app):
    a = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    me = store.user_by_name("manuel")
    pid = add_profile(a)
    assert a.post(f"/profiles/{pid}/aim", data=ROUTINE).status_code == 302
    r = _mine(store, me.id)[0]
    page = a.get(f"/profiles/{pid}/aim").data.decode()
    assert 'value="r_share"' in page and 'id="from-code"' in page
    out = a.post(f"/profiles/{pid}/aim", data={"action": "r_share", "rid": r["id"]}, follow_redirects=True).data.decode()
    code = re.search(r"share the code ([0-9A-Z]{4}-[0-9A-Z]{4})", out).group(1)
    assert rc.codes_for(store.data_dir, me.id) == {r["id"]: code.replace("-", "")} and "Stop sharing" in out
    # the same code again, with the routine as it is now
    a.post(f"/profiles/{pid}/aim", data={"action": "r_share", "rid": r["id"]})
    assert list(rc.codes_for(store.data_dir, me.id).values()) == [code.replace("-", "")]
    # a friend copies it (lower case, spaces, O for 0 all work)
    b = make_user(app, a, "mate")
    mate = store.user_by_name("mate")
    bp = add_profile(b, "Mate", "#EU1")
    typed = code.lower().replace("-", " ").replace("0", "o")
    out = b.post(f"/profiles/{bp}/aim", data={"action": "r_code", "code": typed}, follow_redirects=True).data.decode()
    assert "Added Tuesday flicks (from manuel) to your routines." in out
    got = _mine(store, mate.id)[0]
    assert got["steps"] == "Range: 50 bots, hard" and got["id"] != r["id"] and got["added_by"] == mate.id and got["by"] == "manuel"
    assert b.post(f"/profiles/{bp}/aim", data={"action": "r_code", "code": "ZZZZ-ZZZZ"}, follow_redirects=True).data.decode().count("No routine with that code")
    # someone else's routine can't be shared by you
    assert b.post(f"/profiles/{bp}/aim", data={"action": "r_share", "rid": r["id"]}).status_code == 404
    # stop sharing: the code is gone, the copy stays
    a.post(f"/profiles/{pid}/aim", data={"action": "r_unshare", "rid": r["id"]})
    assert rc.by_code(store.data_dir, code) is None and len(_mine(store, mate.id)) == 1
    # deleting the account drops its codes
    a.post(f"/profiles/{pid}/aim", data={"action": "r_share", "rid": r["id"]})
    from nexus.web.accountdelete import wipe
    wipe(store, app.extensions["nexus"]["runner"], me.id)
    assert rc.codes_for(store.data_dir, me.id) == {}


def test_german_and_version(app):
    import nexus
    a = setup_admin(app)
    pid = add_profile(a)
    html = i18n.translate_html(a.get(f"/profiles/{pid}/aim").data.decode(), "de")
    sec = html.split('id="from-code"', 1)[1].split("</section>", 1)[0]
    assert "A routine from a friend" not in sec and "Add to my routines" not in sec and "gives a code like this" not in sec
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in ("Share", "Stop sharing", "No routine with that code: check it, or ask for a new one."):
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 36, 0)
    assert "## 5.36.0" in (ROOT / "CHANGELOG.md").read_text()
