"""5.131.1: without a saved map or agent list and with valorant-api.com unreachable (a new install, a server without
internet), every page asked again: a page with 13 maps sent 13 requests, each waiting up to 30 s. A failure is now
remembered for 5 minutes; a refresh still asks right away, and the first answer after that is kept as before."""
import json

import pytest
import requests

from nexus import maps as mp


class _Resp:
    def __init__(self, data):
        self.text = json.dumps(data)
        self._data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


@pytest.fixture
def net(monkeypatch):
    calls = []

    def get(url, timeout=0):
        calls.append(url)
        if net.down:
            raise requests.ConnectionError("unreachable")
        return _Resp(net.answer)
    net.down, net.answer, net.calls = True, None, calls
    monkeypatch.setattr(mp.requests, "get", get)
    return net


def test_map_list_failure_is_remembered(tmp_path, net, monkeypatch):
    import synth
    for _ in range(13):                                   # 13 maps on one page: one request, not 13
        with pytest.raises(requests.RequestException):
            mp.MapRegistry(tmp_path).get(name="Ascent")
    assert len(net.calls) == 1
    net.down, net.answer = False, synth.maps_payload()
    with pytest.raises(requests.RequestException):        # still within the 5 minutes
        mp.MapRegistry(tmp_path).get(name="Testmap")
    assert len(net.calls) == 1
    assert mp.MapRegistry(tmp_path).load(refresh=True)    # a refresh asks right away
    assert len(net.calls) == 2 and mp.MapRegistry(tmp_path).get(name="Testmap")
    monkeypatch.setattr(mp.time, "time", lambda: 10**10)  # later: a new install that failed asks again after 5 min
    other = tmp_path / "other"
    mp._FAILED[str(other / "valorant_api_maps.json")] = 10**10 - mp.FIRST_RETRY_S - 1
    assert mp.MapRegistry(other).get(name="Testmap") and len(net.calls) == 3


def test_agent_list_failure_is_remembered(tmp_path, net):
    for _ in range(5):
        with pytest.raises(requests.RequestException):
            mp.AgentRegistry(tmp_path).find(name="Jett")
    assert len(net.calls) == 1
