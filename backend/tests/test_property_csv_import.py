"""Property CSV import (Phase 5, REQ-501 to REQ-507): POST /api/v1/imports/property-csv."""
import os
import uuid

import pytest

from app.routers.v1.imports import get_imports_dir

URL = "/api/v1/imports/property-csv"
EVAL = "/api/v1/evaluations"


@pytest.fixture(name="h")
def h_fixture(client):
    r = client.post("/api/v1/auth/register", json={"email": f"{uuid.uuid4().hex}@example.com", "display_name": "T", "password": "securepassword"})
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


@pytest.fixture(name="imports")
def imports_fixture(client, tmp_path):
    client.app.dependency_overrides[get_imports_dir] = lambda: str(tmp_path / "imports")
    return tmp_path / "imports"


def _post(client, h, text, raw=None):
    raw = text.encode() if raw is None else raw
    return client.post(URL, headers=h, files={"file": ("p.csv", raw, "text/csv")})


def _detail(client, h, id_):
    return client.get(f"{EVAL}/{id_}", headers=h).json()["data"]


def test_basic_import_and_money_parsing(client, h, imports):
    csv_text = 'Property Address,State,Type,Sqft,Year,Price,Rent,Taxes\n1 A St,TX,single-family,"1,500",1990,"$200,000","$1,250.50", 2400 \n'
    r = _post(client, h, csv_text)
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["imported"][0]["index"] == 1 and not d["failed"] and not d["skipped"]
    inp = _detail(client, h, d["imported"][0]["id"])["inputs"]
    assert inp["purchase_price"] == 200000
    assert inp["income"]["monthly_rent"] == 1250.5
    assert inp["property"]["state"] == "Texas" and inp["property"]["asset_type"] == "Single-Family"
    assert inp["property"]["sq_ft"] == 1500
    assert inp["expenses"]["annual_property_taxes"] == 2400


def test_blank_stays_unknown_and_no_zero_fill(client, h, imports):
    r = _post(client, h, "address,rent,taxes,price\n1 A St,,2400,\n")
    inp = _detail(client, h, r.json()["data"]["imported"][0]["id"])["inputs"]
    assert inp["income"].get("monthly_rent") is None
    assert inp.get("purchase_price") is None
    exp = inp["expenses"]
    assert exp["annual_property_taxes"] == 2400
    for k in ("annual_insurance", "monthly_hoa", "monthly_property_management", "monthly_maintenance_reserve"):
        assert exp.get(k) is None
    assert inp.get("rent_ready_repairs") is None


def test_bom_and_ignored_columns(client, h, imports):
    r = _post(client, h, "", raw=b"\xef\xbb\xbfAddress,Owner Name\n1 A St,secretvalue\n")
    d = r.json()["data"]
    assert d["ignored_columns"] == ["Owner Name"] and len(d["imported"]) == 1
    assert "secretvalue" not in r.text


def test_formula_address_stored_as_text(client, h, imports):
    r = _post(client, h, "address\n=HYPERLINK(1)\n")
    d = r.json()["data"]
    assert _detail(client, h, d["imported"][0]["id"])["name"] == "=HYPERLINK(1)"


def test_bad_rows_fail_alone_without_values(client, h, imports):
    r = _post(client, h, "address,price,state,type,sqft\n1 A St,-5,Texas,Condo,\n2 B St,abc,,,\n3 C St,,Narnia,,\n4 D St,,,Castle,\n5 E St,,,,12.5\n6 F St,,,,\n,,,,\n")
    d = r.json()["data"]
    assert [f["index"] for f in d["failed"]] == [1, 2, 3, 4, 5, 7]
    assert [i["index"] for i in d["imported"]] == [6]
    for f in d["failed"]:
        assert "Narnia" not in f["error"] and "abc" not in f["error"] and "Castle" not in f["error"]
    assert "purchase_price" in d["failed"][0]["error"]
    assert client.get(EVAL, headers=h).json()["data"]["counts"]["total"] == 1


def test_duplicates_existing_archived_in_file_and_other_owner(client, h, imports):
    first = _post(client, h, "address\n1 A St\n2 B St\n").json()["data"]
    from sqlmodel import Session

    from app.models.db.deal import Deal
    from tests.conftest import test_engine

    with Session(test_engine) as session:  # ADR-9: /deals refuses evaluations, archive in the DB
        session.get(Deal, first["imported"][1]["id"]).archived = True
        session.commit()
    d = _post(client, h, "address\n1 a st.\n2 B St\n3 C St\n3 c st\n").json()["data"]
    assert [s["index"] for s in d["skipped"]] == [1, 2, 4]
    assert d["skipped"][0]["existing_id"] == first["imported"][0]["id"]
    assert [i["index"] for i in d["imported"]] == [3]
    other = {"Authorization": "Bearer " + client.post("/api/v1/auth/register", json={"email": f"{uuid.uuid4().hex}@example.com", "display_name": "O", "password": "securepassword"}).json()["data"]["access_token"]}
    assert len(_post(client, other, "address\n1 A St\n").json()["data"]["imported"]) == 1


def test_whole_file_errors(client, h, imports):
    assert _post(client, h, "state\nTexas\n").status_code == 422
    assert "state" in _post(client, h, "state\nTexas\n").text
    assert _post(client, h, "address,price,list price\nx,1,2\n").status_code == 422
    assert _post(client, h, "", raw=b"address\n\xff\xfe\n").status_code == 422
    assert _post(client, h, "").status_code == 422
    assert _post(client, h, "", raw=b"address\n" + b"x" * 200000 + b"\n").status_code == 422
    big = "address\n" + "".join(f"{i} St\n" for i in range(2001))
    assert _post(client, h, big).status_code == 422
    assert client.get(EVAL, headers=h).json()["data"]["counts"]["total"] == 0
    assert _post(client, h, "", raw=b"a" * (5 * 1024 * 1024 + 1)).status_code == 413


def test_source_preserved_as_csv(client, h, imports):
    raw = b"address\n1 A St\n"
    _post(client, h, "", raw=raw)
    files = os.listdir(imports)
    assert len(files) == 1 and files[0].endswith(".csv")
    assert (imports / files[0]).read_bytes() == raw
