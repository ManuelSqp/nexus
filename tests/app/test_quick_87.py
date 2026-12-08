"""5.87: warm-ups for the time you have, before ranked, the 5-minute drill."""
from helpers import add_profile, setup_admin

from nexus.stats import trainer as tr


def test_quick_plans():
    q = tr.quick_plans([])
    for k, mins in (("quick5", 5), ("quick10", 10), ("quick15", 15)):
        total = sum(i["seconds"] + 5 for i in q[k]["items"])
        assert q[k]["items"] and total <= mins * 60 + 60
    assert len(q["quick15"]["items"]) > len(q["quick5"]["items"])
    assert sum(i["seconds"] + 5 for i in q["ranked"]["items"]) <= 7 * 60 and q["ranked"]["kind"] == "warmup"
    assert q["micro"]["items"] and q["micro"]["kind"] == "training"


def test_page(app):
    c = setup_admin(app)
    pid = add_profile(c, "adv1ce", "#LFT")
    page = c.get(f"/profiles/{pid}/trainer?plan=ranked").data.decode()
    assert 'data-plan="ranked"' in page and 'data-plan="quick10"' in page
