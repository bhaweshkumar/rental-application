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
    assert [f["index"] for f in d["failed"]] == [1, 2, 3, 4, 5]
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


# ---- fix wave ----
from app.services import property_csv_import_service as svc  # noqa: E402


@pytest.mark.parametrize("cell,expected", [("1,250.50", 1250.5), ("$ 1,250", 1250.0), ("1500.0", 1500.0), ("1500", 1500.0)])
def test_number_accepts(cell, expected):
    assert svc._number(cell) == expected


@pytest.mark.parametrize("cell", ["1,5", "1.234,56", "-5", "abc", "1,2345", "1e5", "1,250,", "12.5.1", ""])
def test_number_rejects(cell):
    with pytest.raises(ValueError):
        svc._number(cell)


def test_locale_cell_fails_row_by_field_name(client, h, imports):
    d = _post(client, h, "address,price\n1 A St,\"1,5\"\n2 B St,\"1.234,56\"\n").json()["data"]
    assert [f["error"] for f in d["failed"]] == ["invalid fields: purchase_price"] * 2


def test_int_fields_whole_only():
    v, bad = svc._row_inputs({"address": "x", "sq_ft": "1500.0", "year_built": "12.5"})
    assert bad == ["year_built"]
    v, bad = svc._row_inputs({"address": "x", "sq_ft": "1500.0"})
    assert v.property.sq_ft == 1500


def test_generic_exception_message_never_echoed(client, h, imports, monkeypatch):
    def boom(profile):
        raise ValueError("leak SECRETCELL")
    parsed = svc.parse_property_csv(b"address\n1 A St\n")
    r = svc.import_csv_rows(parsed, {}, boom)
    assert "SECRETCELL" not in str(r) and r["failed"][0]["error"] == "row could not be imported"


def test_blank_lines_skipped_but_numbered(client, h, imports):
    d = _post(client, h, "address\n1 A St\n\n,\n2 B St\n").json()["data"]
    assert [i["index"] for i in d["imported"]] == [1, 4]
    assert not d["failed"]
    big = "address\n" + "\n" * 3000 + "1 Z St\n"
    assert _post(client, h, big).status_code == 200


def test_row_cap_boundary(client, h, imports):
    ok = "address\n" + "".join(f"{i} St\n" for i in range(2000))
    assert len(_post(client, h, ok).json()["data"]["imported"]) == 2000
    assert _post(client, h, ok + "2000 St\n").status_code == 422


def test_all_state_codes():
    from app.constants import US_STATES
    assert len(svc._STATE_CODES) == 50 and set(svc._STATE_CODES.values()) == {s for s in US_STATES if s}
    for code, name in {"AL": "Alabama", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NM": "New Mexico",
                       "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "WV": "West Virginia", "WY": "Wyoming",
                       "MO": "Missouri", "MT": "Montana", "MS": "Mississippi", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts"}.items():
        assert svc._STATE_CODES[code] == name


def test_header_normalization_and_duplicates():
    p = svc.parse_property_csv(b"  Sq. Ft ,Year-Built, ASKING_PRICE,Monthly HOA,Property Address\n")
    assert sorted(p.columns.values()) == sorted(["sq_ft", "year_built", "purchase_price", "monthly_hoa", "address"])
    with pytest.raises(svc.CsvFileError):
        svc.parse_property_csv(b"address,Street Address\n")


def test_row_rejections_and_paths(client, h, imports):
    long_addr = "a" * 301
    csv_text = f"address,state,type,price,sqft\n{long_addr},,,,\n1 A St,tx,condo,,\n2 B St,Zz,,,\n3 C St,,Dome,,\n4 D St,,,2e12,\n5 E St,,,,99999999999\n"
    d = _post(client, h, csv_text).json()["data"]
    assert [f["index"] for f in d["failed"]] == [1, 3, 4, 5, 6]
    assert [i["index"] for i in d["imported"]] == [2]
    inp = _detail(client, h, d["imported"][0]["id"])["inputs"]
    assert inp["property"]["state"] == "Texas" and inp["property"]["asset_type"] == "Condo"
    assert client.get(EVAL, headers=h).json()["data"]["counts"]["total"] == 1


def test_scoped_zero_default_still_fills():
    from app.models.schemas.evaluations import EvaluationInputs
    from app.services import evaluation_service as es
    inputs = EvaluationInputs.model_validate({"property": {"state": "Texas"}, "expenses": {"mode": "itemized", "annual_property_taxes": 1}})
    p = es.apply_inputs(es.build_new_profile("a", "a"), inputs)
    assert p.expense_line_items.monthly_hoa == 0.0 and p.verdict_inputs.rent_ready_repairs == 0.0
    q = es.apply_inputs(es.build_new_profile("a", "a"), inputs, scoped_zero=False)
    assert q.expense_line_items.monthly_hoa is None and q.verdict_inputs.rent_ready_repairs is None


def test_source_mode_and_kept_on_parse_failure(client, h, imports):
    assert _post(client, h, "state\nTexas\n").status_code == 422
    f = list(imports.iterdir())
    assert len(f) == 1 and oct(f[0].stat().st_mode & 0o777) == "0o600"


def test_failed_report_has_no_cell_values(client, h, imports):
    r = _post(client, h, "address,price,state\n1 A St,VALUE9,Nowhere\n")
    assert "VALUE9" not in r.text and "Nowhere" not in r.text and "1 A St" not in str(r.json()["data"]["failed"])


def test_crm_route_unchanged(client, h, imports):
    import json
    raw = json.dumps([{"id": "1", "property_details": {"address": "9 Z St"}}]).encode()
    r = client.post("/api/v1/imports/crm-deals", headers=h, files={"file": ("d.json", raw, "application/json")})
    d = r.json()["data"]
    assert d["imported"][0]["index"] == 0 and "ignored_columns" not in d
    assert list(imports.iterdir())[0].name.startswith("crm-import-")


def test_mid_create_failure_leaves_no_partial_row_and_others_import(client, h, imports, monkeypatch):
    from app.repositories.base import BaseRepository
    real, calls = BaseRepository.create, []

    def flaky(self, db, *, obj):
        calls.append(obj.address)
        if len(calls) == 2:  # row 2: staged in the session, then the create fails before commit
            db.add(obj)
            raise RuntimeError("boom SECRETCELL")
        return real(self, db, obj=obj)

    monkeypatch.setattr(BaseRepository, "create", flaky)
    r = _post(client, h, "address\n1 A St\n2 B St\n3 C St\n")
    d = r.json()["data"]
    assert r.status_code == 200, r.text
    assert [i["index"] for i in d["imported"]] == [1, 3]
    assert d["failed"] == [{"index": 2, "error": "row could not be imported"}]
    assert "SECRETCELL" not in r.text and "B St" not in str(d["failed"])
    names = [e["address"] for e in client.get(EVAL, headers=h).json()["data"]["items"]]
    assert sorted(names) == ["1 A St", "3 C St"]


DRY_FILE = "address,price,rent\n1 A St,100000,1000\n2 B St,xx,yy\n1 a st,1,1\n,5,5\n3 C St,200000,2000\n"


def test_dry_run_matches_real_import_and_writes_nothing(client, h, imports):
    pre = client.get(EVAL, headers=h).json()["data"]
    r = client.post(URL + "?dry_run=true", headers=h, files={"file": ("p.csv", DRY_FILE.encode(), "text/csv")})
    assert r.status_code == 200, r.text
    dry = r.json()["data"]
    assert dry["dry_run"] is True
    assert all("id" not in i for i in dry["imported"])
    assert client.get(EVAL, headers=h).json()["data"] == pre
    assert not imports.exists() or not list(imports.iterdir())
    real = _post(client, h, DRY_FILE).json()["data"]
    assert "dry_run" not in real
    strip = lambda d: {k: [{a: b for a, b in e.items() if a != "id"} for e in d[k]] for k in ("imported", "skipped", "failed")}  # noqa: E731
    assert strip(dry) == strip(real)
    assert dry["failed"][0]["error"] == "invalid fields: monthly_rent, purchase_price"


@pytest.mark.parametrize("flag,code", [("false", 200), ("maybe", 422)])
def test_dry_run_flag_parsing(client, h, imports, flag, code):
    r = client.post(f"{URL}?dry_run={flag}", headers=h, files={"file": ("p.csv", b"address\n1 A St\n", "text/csv")})
    assert r.status_code == code
    if code == 200:
        assert "id" in r.json()["data"]["imported"][0]


def test_dry_run_keeps_whole_file_rejections(client, h, imports):
    r = client.post(URL + "?dry_run=true", headers=h, files={"file": ("p.csv", b"nothing,here\n1,2\n", "text/csv")})
    assert r.status_code == 422
