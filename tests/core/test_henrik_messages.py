"""5.23.3: HenrikDev's errors in plain words. A page used to show "HTTP 404 for /valorant/v4/matches/eu/pc/test/test:
[{'code': 23, ...}]"; now it says what happened and what to do, and the server log keeps HenrikDev's answer."""
import json
import logging
from pathlib import Path

import pytest
import requests

from helpers import add_profile, setup_admin  # noqa: F401

from nexus import henrik as h
from nexus import i18n, pipeline

ROOT = Path(__file__).parents[2]


class _Resp:
    def __init__(self, status, body):
        self.status_code, self.headers = status, {}
        self._body = body
        self.text = body if isinstance(body, str) else json.dumps(body)

    def json(self):
        if isinstance(self._body, str):
            raise ValueError("not JSON")
        return self._body


class _Session:
    def __init__(self, status=200, body=None, exc=None):
        self.status, self.body, self.exc = status, body, exc

    def get(self, url, params=None, headers=None, timeout=None):
        if self.exc:
            raise self.exc
        return _Resp(self.status, self.body)


def _err(status, codes=(), msg="x"):
    return {"errors": [{"code": c, "message": msg, "status": status, "details": None} for c in codes]}


def _client(tmp_path, **kw):
    return h.HenrikClient("HDEV-test", tmp_path, max_retries=0, session=_Session(**kw))


@pytest.mark.parametrize("status,codes,want", [
    (404, [23], h.NO_REGION), (404, [22], h.UNKNOWN_ID), (404, [24], h.MESSAGES[24]), (404, [25], h.MESSAGES[25]),
    (404, [26], h.MESSAGES[26]), (400, [6], h.MESSAGES[6]), (400, [42], h.MESSAGES[42]), (404, [46], h.MESSAGES[46]),
    (401, [0], h.NO_KEY), (403, [0], h.NO_KEY), (429, [0], h.BUSY), (500, [1], h.DOWN), (503, [], h.DOWN),
    (404, [0], h.NOT_FOUND), (400, [30], h.OTHER), (418, [], h.OTHER)])
def test_each_error_in_plain_words(tmp_path, status, codes, want):
    with pytest.raises(h.HenrikError) as e:
        _client(tmp_path, status=status, body=_err(status, codes))._get("/valorant/v4/matches/eu/pc/test/test")
    assert str(e.value) == want and e.value.status == status and e.value.code == (codes[0] if codes else None)
    assert "HTTP" not in str(e.value) and "/valorant/" not in str(e.value)
    assert e.value.detail.startswith(f"HTTP {status} for /valorant/v4/matches/eu/pc/test/test")


def test_the_log_keeps_what_henrikdev_said(tmp_path, caplog):
    caplog.set_level(logging.INFO, logger="nexus.henrik")
    body = _err(404, [23], "Region not found. Please ask the user to play a game (can be deathmatch or whatever)")
    with pytest.raises(h.HenrikError) as e:
        _client(tmp_path, status=404, body=body).match_history("eu", "pc", "test", "test")
    assert str(e.value) == h.NO_REGION and "Deathmatch" in str(e.value)
    assert "HTTP 404 for /valorant/v4/matches/eu/pc/test/test" in caplog.text and "'code': 23" in caplog.text


def test_no_json_no_answer(tmp_path):
    with pytest.raises(h.HenrikError) as e:
        _client(tmp_path, status=502, body="<html>Bad gateway</html>")._get("/valorant/v1/status/eu")
    assert str(e.value) == h.DOWN and "Bad gateway" in e.value.detail
    with pytest.raises(h.HenrikError) as e:
        _client(tmp_path, exc=requests.ConnectionError("down"))._get("/valorant/v1/status/eu")
    assert str(e.value) == h.OFFLINE and e.value.status is None and "ConnectionError" in e.value.detail


def test_the_player_page_says_it_plainly(app, tmp_path, monkeypatch):  # noqa: F811
    c = setup_admin(app)
    pid = add_profile(c)
    body = _err(404, [23], "Region not found. Please ask the user to play a game (can be deathmatch or whatever)")
    monkeypatch.setattr(pipeline, "get_client", lambda cfg: _client(tmp_path, status=404, body=body))
    page = c.get(f"/profiles/{pid}").data.decode()
    assert "play one match with it (a Deathmatch is enough)" in page.replace("Play", "play")
    assert "HTTP 404" not in page and "/valorant/v4" not in page and "&#39;code&#39;" not in page
    de = i18n.translate_html(f'<div class="flash error">{h.NO_REGION}</div>', "de")
    assert "Deathmatch reicht" in de


def test_key_test_reads_the_status(app, monkeypatch):  # noqa: F811
    c = setup_admin(app)
    add_profile(c)

    def nope(self, path, params=None):
        raise h.HenrikError(h.NOT_FOUND, status=404, code=0, detail="HTTP 404 for x")
    monkeypatch.setattr(h.HenrikClient, "_get", nope)
    assert "didn't find your first player" in c.post("/settings/test/henrik").get_json()["msg"]

    def refused(self, path, params=None):
        raise h.HenrikError(h.NO_KEY, status=403, code=0, detail="HTTP 403 for x")
    monkeypatch.setattr(h.HenrikClient, "_get", refused)
    assert c.post("/settings/test/henrik").get_json()["msg"] == "The key was refused (HTTP 401/403)."


def test_texts_and_version():
    import nexus
    de = json.loads((ROOT / "nexus/i18n/de.json").read_text())
    for k in [h.UNKNOWN_ID, h.NO_REGION, h.NO_KEY, h.BUSY, h.DOWN, h.OFFLINE, h.NOT_FOUND, h.OTHER, *h.MESSAGES.values()]:
        assert k in de and "ß" not in de[k], k
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 23, 3)
    assert "## 5.23.3" in (ROOT / "CHANGELOG.md").read_text()
