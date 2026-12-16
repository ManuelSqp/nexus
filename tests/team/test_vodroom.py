"""5.119: the review room (watch a recording together, draw, comment, to the playbook)."""
import pytest
import yaml
from helpers import add_profile, setup_admin

from nexus.web import vodroom as vr


def test_clean_strokes_and_playbook_note():
    s = vr.clean_strokes([{"c": "#ff4655", "k": "arrow", "p": [[0.1, 0.2], [0.5, 0.5], [2, 2], ["x", 1]]},
                          {"c": "red", "p": [[0, 0], [1, 1]]}, {"p": [[0.5, 0.5]]}, "junk"])
    assert s == [{"c": "#ff4655", "k": "arrow", "p": [[0.1, 0.2], [0.5, 0.5]]},
                 {"c": vr.COLOURS[0], "k": "line", "p": [[0, 0], [1, 1]]}]
    pb = "# our book\nprinciples:\n  - \"Trade every entry\"\nreview_notes:\n  - \"old\"\n\nmaps:\n  Bind: {}\n"
    out = vr.playbook_with_note(pb, 'Bind: "late" rotate')
    doc = yaml.safe_load(out)
    assert doc["review_notes"] == ["old", 'Bind: "late" rotate'] and doc["maps"] == {"Bind": {}} and out.startswith("# our book")
    assert yaml.safe_load(vr.playbook_with_note("", "first"))["review_notes"] == ["first"]
    with pytest.raises(ValueError):
        vr.playbook_with_note("review_notes: nope\n", "x")
    assert vr.clock(83) == "1:23" and vr.clock(3725) == "1:02:05"


def test_room_flow(app, tmp_path):
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    uid = store.user_by_name("manuel").id
    tid = store.create_team(uid, "Squad")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter"}])
    vod = tmp_path / "match.mp4"
    vod.write_bytes(b"\x00" * 2048)
    store.create_job("j1", pid, "m1", "full", vod_path=str(vod), map_name="Bind")
    store.update_job("j1", status="done", score="13-9")
    page = c.get(f"/teams/{tid}/review-room").data.decode()
    assert "Bind 13-9" in page
    r = c.post(f"/teams/{tid}/review-room", data={"job": "j1"})
    rid = r.headers["Location"].rsplit("/", 1)[1]
    assert "vr-boot" in c.get(f"/teams/{tid}/review-room/{rid}").data.decode()
    assert c.get(f"/teams/{tid}/review-room/{rid}/vod", headers={"Range": "bytes=0-9"}).status_code == 206
    api = f"/teams/{tid}/review-room/{rid}/api"
    j = c.post(api, json={"do": "state", "playing": True, "t": 42.5}).get_json()
    assert j["state"]["playing"] and j["state"]["t"] == 42.5 and j["state"]["rev"] == 2
    assert c.post(api, json={"do": "comment", "t": 10, "text": ""}).status_code == 400
    c.post(api, json={"do": "comment", "t": 50, "text": "rotate later", "strokes": [{"c": "#35d0a0", "p": [[0, 0], [0.4, 0.4]]}]})
    j = c.post(api, json={"do": "comment", "t": 12, "text": "nice trade"}).get_json()
    assert [x["text"] for x in j["comments"]] == ["nice trade", "rotate later"] and j["comments"][1]["strokes"]
    j = c.post(api, json={"do": "playbook", "id": j["comments"][1]["id"]}).get_json()
    assert j["comments"][1]["playbook"]
    assert "rotate later" in yaml.safe_load(store.team_playbook(tid))["review_notes"][0]
    j = c.post(api, json={"do": "delete", "id": j["comments"][0]["id"]}).get_json()
    assert len(j["comments"]) == 1
    g = c.get(api).get_json()
    assert g["here"] == ["manuel"] or len(g["here"]) == 1
    assert c.post(f"/teams/{tid}/review-room", data={"job": "nope"}).status_code == 404
    c.post(f"/teams/{tid}/review-room/{rid}/delete")
    assert c.get(f"/teams/{tid}/review-room/{rid}").status_code == 404


def test_playbook_errors_stay_generic(app, tmp_path):
    """A broken playbook: a clear 400 without the parser's message (CodeQL: no exception details in answers)."""
    c = setup_admin(app)
    store = app.extensions["nexus"]["store"]
    pid = add_profile(c)
    tid = store.create_team(store.user_by_name("manuel").id, "Squad")
    store.update_team(tid, members=[{"pid": pid, "kind": "starter"}])
    vod = tmp_path / "m.mp4"
    vod.write_bytes(b"\x00" * 64)
    store.create_job("j1", pid, "m1", "full", vod_path=str(vod), map_name="Bind")
    store.update_job("j1", status="done")
    rid = c.post(f"/teams/{tid}/review-room", data={"job": "j1"}).headers["Location"].rsplit("/", 1)[1]
    api = f"/teams/{tid}/review-room/{rid}/api"
    cid = c.post(api, json={"do": "comment", "t": 3, "text": "hold B"}).get_json()["comments"][0]["id"]
    store.set_team_playbook(tid, "principles: [unclosed\n")
    r = c.post(api, json={"do": "playbook", "id": cid})
    assert r.status_code == 400 and "Playbook page" in r.get_json()["error"] and "line" not in r.get_json()["error"]
    store.set_team_playbook(tid, "notes: " + "x" * 200000 + "\n")              # too long
    r = c.post(api, json={"do": "playbook", "id": cid})
    assert r.status_code == 400 and "Playbook page" in r.get_json()["error"]
