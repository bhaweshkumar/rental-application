"""REQ-3011 to REQ-3014 and REQ-3022 (checklist routes)."""
import uuid

import pytest

from tests.attachment_helpers import PDF, jpeg
from tests.test_attachments_api import _archive, _deal, _headers, _up, h_fixture  # noqa: F401


def _create(client, h, d):
    return client.post(f"/api/v1/deals/{d}/inspection", headers=h)


def _patch(client, h, d, item, **body):
    return client.patch(f"/api/v1/deals/{d}/inspection/items/{item}", headers=h, json=body)


def test_create_once_from_template_in_order(client, h):
    d = _deal(client, h)
    assert client.get(f"/api/v1/deals/{d}/inspection", headers=h).status_code == 404
    r = _create(client, h, d)
    assert r.status_code == 201
    cl = r.json()["data"]
    assert len(cl["items"]) == 25 and all(i["state"] == "unknown" and not i["is_custom"] for i in cl["items"])
    assert [i["position"] for i in cl["items"]] == list(range(25))
    groups = list(dict.fromkeys(i["group_name"] for i in cl["items"]))
    assert groups == ["Exterior", "Roof", "Foundation", "Plumbing", "Electrical", "HVAC", "Interior", "Safety"]
    assert cl["summary"] == {"pass": 0, "fail": 0, "unknown": 25}
    assert _create(client, h, d).status_code == 409
    assert client.get(f"/api/v1/deals/{d}/inspection", headers=h).json()["data"]["id"] == cl["id"]


def test_state_note_and_summary(client, h):
    d = _deal(client, h)
    items = _create(client, h, d).json()["data"]["items"]
    a, b, c = (i["id"] for i in items[:3])
    assert _patch(client, h, d, a, state="bogus").status_code == 422
    assert _patch(client, h, d, a, state=None).status_code == 422
    r = _patch(client, h, d, a, note="Needs paint").json()["data"]
    assert r["items"][0]["state"] == "unknown" and r["items"][0]["note"] == "Needs paint" and r["summary"]["unknown"] == 25
    assert _patch(client, h, d, a, note="").json()["data"]["items"][0]["note"] is None
    assert _patch(client, h, d, a, note="x" * 1001).status_code == 422
    _patch(client, h, d, a, state="pass")
    r = _patch(client, h, d, b, state="fail").json()["data"]
    assert r["summary"] == {"pass": 1, "fail": 1, "unknown": 23}
    assert _patch(client, h, d, str(uuid.uuid4()), state="pass").status_code == 404


def test_custom_item_add_and_delete(client, h):
    d = _deal(client, h)
    _create(client, h, d)
    r = client.post(f"/api/v1/deals/{d}/inspection/items", headers=h, json={"label": "Garage door"})
    assert r.status_code == 201
    last = r.json()["data"]["items"][-1]
    assert last["is_custom"] and last["group_name"] == "Custom" and last["position"] == 25
    assert client.post(f"/api/v1/deals/{d}/inspection/items", headers=h, json={"label": ""}).status_code == 422
    assert client.delete(f"/api/v1/deals/{d}/inspection/items/{last['id']}", headers=h).status_code == 204
    first = client.get(f"/api/v1/deals/{d}/inspection", headers=h).json()["data"]["items"][0]["id"]
    assert client.delete(f"/api/v1/deals/{d}/inspection/items/{first}", headers=h).status_code == 204
    assert len(client.get(f"/api/v1/deals/{d}/inspection", headers=h).json()["data"]["items"]) == 24


def test_photo_links_validation(client, h):
    d, other = _deal(client, h), _deal(client, h)
    item = _create(client, h, d).json()["data"]["items"][0]["id"]
    photos = [_up(client, h, d, name=f"{n}.jpg").json()["data"]["id"] for n in range(6)]
    pdf = _up(client, h, d, PDF, "r.pdf").json()["data"]["id"]
    foreign = _up(client, h, other).json()["data"]["id"]
    assert _patch(client, h, d, item, attachment_ids=photos[:5]).json()["data"]["items"][0]["attachment_ids"] == photos[:5]
    assert _patch(client, h, d, item, attachment_ids=photos).status_code == 422
    assert _patch(client, h, d, item, attachment_ids=[pdf]).status_code == 422
    assert _patch(client, h, d, item, attachment_ids=[foreign]).status_code == 422
    assert _patch(client, h, d, item, attachment_ids=[photos[0], photos[0]]).status_code == 422
    assert _patch(client, h, d, item, attachment_ids=[]).json()["data"]["items"][0]["attachment_ids"] == []


def test_archived_checklist_readable_not_writable(client, h):
    d = _deal(client, h)
    item = _create(client, h, d).json()["data"]["items"][0]["id"]
    _archive(client, h, d)
    base = f"/api/v1/deals/{d}/inspection"
    for r in (_patch(client, h, d, item, state="pass"), client.post(f"{base}/items", headers=h, json={"label": "x"}),
              client.delete(f"{base}/items/{item}", headers=h), client.delete(base, headers=h)):
        assert r.status_code == 409
    assert client.get(base, headers=h).status_code == 200
    assert _create(client, h, _deal(client, h)).status_code == 201


def test_delete_checklist_and_other_user_404(client, h):
    d = _deal(client, h)
    _create(client, h, d)
    assert client.get(f"/api/v1/deals/{d}/inspection", headers=_headers(client)).status_code == 404
    assert client.delete(f"/api/v1/deals/{d}/inspection", headers=h).status_code == 204
    assert client.delete(f"/api/v1/deals/{d}/inspection", headers=h).status_code == 404
    assert _create(client, h, d).status_code == 201


def test_whitespace_only_label_rejected(client, h):
    d = _deal(client, h)
    _create(client, h, d)
    r = client.post(f"/api/v1/deals/{d}/inspection/items", headers=h, json={"label": "   "})
    assert r.status_code == 422
    assert len(client.get(f"/api/v1/deals/{d}/inspection", headers=h).json()["data"]["items"]) == 25
