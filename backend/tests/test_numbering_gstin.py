import json

import pytest

from app import gstin as gstin_mod
from app.config import get_settings
from app.gstin import checksum_char, is_valid, parse_provider_response
from app.routers.numbering import financial_year


def test_gstin_check_digit():
    assert is_valid("27AAPFU0939F1ZV")
    assert is_valid("33ABCDE1234F1Z7")
    assert not is_valid("33ABCDE1234F1Z5")  # wrong check digit
    assert checksum_char("29AAGCB7383J1Z") == "4"


def test_customer_with_bad_check_digit_rejected(admin):
    r = admin.post("/api/customers", json={"name": "Typo", "gstin": "33ABCDE1234F1Z5"})
    assert r.status_code == 422
    assert "check digit" in r.text


def test_gstin_lookup_offline_info_and_existing_customer(admin):
    admin.post("/api/customers", json={"name": "Known Buyer", "gstin": "29AAGCB7383J1Z4"}).raise_for_status()
    r = admin.get("/api/gstin/29aagcb7383j1z4").json()
    assert r["state_code"] == "29" and r["pan"] == "AAGCB7383J"
    assert r["existing_customer"]["name"] == "Known Buyer"
    assert r["lookup_available"] is False
    r = admin.get("/api/gstin/29AAGCB7383J1Z4", params={"fetch": "true"}).json()
    assert "not set up" in r["lookup_error"]
    assert admin.get("/api/gstin/29AAGCB7383J1Z5").status_code == 400


def test_parse_portal_style_response():
    payload = {"flag": True, "data": {"lgnm": "RAVI KUMAR", "tradeNam": "RAVI GARMENTS", "sts": "Active",
                                      "pradr": {"addr": {"bno": "12", "st": "Gandhi Road", "loc": "Tiruppur",
                                                         "dst": "Tiruppur", "stcd": "Tamil Nadu", "pncd": "641601"}}}}
    d = parse_provider_response(payload)
    assert d["trade_name"] == "RAVI GARMENTS" and d["legal_name"] == "RAVI KUMAR"
    assert d["address"] == "12, Gandhi Road, Tiruppur, Tiruppur, Tamil Nadu - 641601"
    assert d["status"] == "Active"
    with pytest.raises(gstin_mod.LookupError_):
        parse_provider_response({"flag": False, "message": "Invalid GSTIN"})


def test_fetch_uses_key_and_caches(admin, monkeypatch):
    calls = []

    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n): return json.dumps({"flag": True, "data": {"lgnm": "X TRADERS", "pradr": {"adr": "Erode"}}}).encode()

    def fake_urlopen(req, timeout):
        calls.append(req.full_url)
        return FakeResponse()

    monkeypatch.setattr(get_settings(), "gstin_api_key", "test-key")
    monkeypatch.setattr(gstin_mod.urllib.request, "urlopen", fake_urlopen)
    for _ in range(2):
        r = admin.get("/api/gstin/24AAACC1206D1ZM", params={"fetch": "true"}).json()
        assert r["details"]["legal_name"] == "X TRADERS" and r["details"]["address"] == "Erode"
    assert calls == ["https://sheet.gstincheck.co.in/check/test-key/24AAACC1206D1ZM"]  # second call was cached


def _setup(admin):
    c = admin.post("/api/customers", json={"name": "Num Buyer"}).json()["id"]
    p = admin.post("/api/products", json={"name": "Lining", "rate": "50", "gst_rate": "5", "stock_qty": "1000"}).json()["id"]
    return c, p


def test_set_next_number_for_next_year_and_guard(admin):
    from datetime import date
    cid, pid = _setup(admin)
    fy = financial_year(date.today())
    start = int(fy[:4])
    next_fy = f"{start + 1}-{str(start + 2)[-2:]}"

    info = admin.get("/api/numbering").json()
    assert {y["financial_year"] for y in info["years"]} >= {fy, next_fy}

    r = admin.put("/api/numbering", json={"financial_year": next_fy, "next_seq": 101})
    assert r.status_code == 200 and r.json()["next_invoice_no"].endswith(f"/{next_fy}/0101")

    # current year: jump ahead, bill, then try to go backwards
    used = admin.get("/api/numbering").json()["selected"]["next_seq"]
    admin.put("/api/numbering", json={"financial_year": fy, "next_seq": used + 50}).raise_for_status()
    inv = admin.post("/api/invoices", json={"customer_id": cid, "items": [{"product_id": pid, "qty": "1"}]}).json()
    assert inv["invoice_no"].endswith(f"/{fy}/{used + 50:04d}")
    r = admin.put("/api/numbering", json={"financial_year": fy, "next_seq": used + 10})
    assert r.status_code == 400 and "already used" in r.json()["detail"]

    assert admin.put("/api/numbering", json={"financial_year": "2026-28", "next_seq": 5}).status_code == 422
    page = admin.get("/api/invoices", params={"fy": fy}).json()
    assert all(i["invoice_no"].split("/")[1] == fy for i in page["items"])


def test_staff_cannot_change_numbering(admin):
    admin.post("/api/users", json={"username": "staffnum", "password": "staff-pass-1"}).raise_for_status()
    admin.post("/api/auth/logout")
    admin.post("/api/auth/login", json={"username": "staffnum", "password": "staff-pass-1"}).raise_for_status()
    assert admin.put("/api/numbering", json={"financial_year": "2027-28", "next_seq": 5}).status_code == 403


def test_company_with_old_invalid_gstin_still_loads(admin):
    """A GSTIN saved before the check-digit rule must still be readable, not crash the page."""
    from app.database import SessionLocal
    from app.models import Company

    with SessionLocal() as db:
        company = db.query(Company).first()
        company.gstin = "33ABCDE1234F1Z5"
        db.commit()
    r = admin.get("/api/company")
    assert r.status_code == 200 and r.json()["gstin"] == "33ABCDE1234F1Z5"


def test_admin_saves_lookup_key_in_settings(admin, monkeypatch):
    calls = []

    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n): return json.dumps({"flag": True, "data": {"tradeNam": "Y SILKS"}}).encode()

    monkeypatch.setattr(gstin_mod.urllib.request, "urlopen", lambda req, timeout: calls.append(req.full_url) or FakeResponse())
    assert admin.get("/api/settings/gstin-key").json()["configured"] is False

    r = admin.put("/api/settings/gstin-key", json={"api_key": "abcd1234wxyz"})
    assert r.status_code == 200
    assert r.json() == {"configured": True, "source": "settings", "hint": "••••wxyz"}
    assert "abcd1234wxyz" not in admin.get("/api/settings/gstin-key").text  # never sent back

    d = admin.get("/api/gstin/29AAGCB7383J1Z4", params={"fetch": "true"}).json()
    assert d["details"]["trade_name"] == "Y SILKS"
    assert calls == ["https://sheet.gstincheck.co.in/check/abcd1234wxyz/29AAGCB7383J1Z4"]

    assert admin.put("/api/settings/gstin-key", json={"api_key": "bad/key"}).status_code == 422
    assert admin.delete("/api/settings/gstin-key").json()["configured"] is False


def test_staff_cannot_see_or_set_lookup_key(admin):
    admin.post("/api/users", json={"username": "staffkey", "password": "staff-pass-1"}).raise_for_status()
    admin.post("/api/auth/logout")
    admin.post("/api/auth/login", json={"username": "staffkey", "password": "staff-pass-1"}).raise_for_status()
    assert admin.get("/api/settings/gstin-key").status_code == 403
    assert admin.put("/api/settings/gstin-key", json={"api_key": "abcd1234"}).status_code == 403
