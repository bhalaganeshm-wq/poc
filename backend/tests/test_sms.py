import base64
import io
import json
import urllib.error
import urllib.parse

import pytest

from app import sms as sms_mod
from app.sms import normalize_indian_mobile

TW_SID = "AC" + "a1" * 16
TW_TOKEN = "f0" * 16


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n):
        return json.dumps(self.body).encode()


@pytest.fixture()
def gateway(monkeypatch):
    sent = []

    def fake_urlopen(req, timeout):
        entry = {"url": req.full_url, "headers": {k.lower(): v for k, v in req.header_items()}}
        if "twilio" in req.full_url:
            entry["form"] = dict(urllib.parse.parse_qsl(req.data.decode()))
            sent.append(entry)
            return FakeResponse({"sid": "SM123", "status": "queued"})
        entry["body"] = json.loads(req.data)
        sent.append(entry)
        return FakeResponse({"data": {"success": True, "smsBatchId": "batch-1", "recipientCount": 1}})

    monkeypatch.setattr(sms_mod.urllib.request, "urlopen", fake_urlopen)
    return sent


def _bill(admin):
    c = admin.post("/api/customers", json={"name": "Sms Buyer", "phone": "9123456780"}).json()["id"]
    p = admin.post("/api/products", json={"name": "Voile", "rate": "90", "gst_rate": "5", "stock_qty": "50"}).json()["id"]
    return admin.post("/api/invoices", json={"customer_id": c, "items": [{"product_id": p, "qty": "2"}]}).json()["id"]


def test_normalize_indian_mobile():
    assert normalize_indian_mobile("98765 43210") == "+919876543210"
    assert normalize_indian_mobile("09876543210") == "+919876543210"
    assert normalize_indian_mobile("+91-98765-43210") == "+919876543210"
    assert normalize_indian_mobile("12345") == ""
    assert normalize_indian_mobile("5876543210") == ""  # Indian mobiles start 6-9


def test_textbee_settings_test_and_invoice_send(admin, gateway):
    assert admin.get("/api/sms/status").json() == {"enabled": False}

    r = admin.put("/api/settings/sms", json={"provider": "textbee", "api_key": "tb-key-12345678", "device_id": "dev123"})
    s = r.json()
    assert s["provider"] == "textbee" and s["configured"] is True
    assert s["textbee"] == {"configured": True, "hint": "••••5678", "device_id": "dev123"}
    assert "tb-key-12345678" not in admin.get("/api/settings/sms").text

    r = admin.post("/api/settings/sms/test", json={"phone": "98765 43210"})
    assert r.status_code == 200 and r.json()["to"] == "+919876543210"
    assert gateway[-1]["url"] == "https://api.textbee.dev/api/v1/gateway/send-sms"
    assert gateway[-1]["headers"]["x-api-key"] == "tb-key-12345678"
    assert gateway[-1]["body"]["recipients"] == ["+919876543210"] and gateway[-1]["body"]["deviceId"] == "dev123"

    inv = _bill(admin)
    r = admin.post(f"/api/sms/invoice/{inv}", json={"phone": "9123456780", "message": "Your bill is ready"})
    assert r.status_code == 200 and r.json()["id"] == "batch-1"

    admin.put("/api/settings/sms", json={"provider": "textbee", "device_id": ""}).raise_for_status()  # keeps key
    admin.post("/api/settings/sms/test", json={"phone": "9876543210"}).raise_for_status()
    assert "deviceId" not in gateway[-1]["body"]

    assert admin.post("/api/settings/sms/test", json={"phone": "1234567890"}).status_code == 400
    admin.delete("/api/settings/sms").raise_for_status()
    assert admin.get("/api/sms/status").json() == {"enabled": False}


def test_twilio_settings_and_send(admin, gateway):
    r = admin.put("/api/settings/sms", json={"provider": "twilio", "account_sid": TW_SID, "auth_token": TW_TOKEN,
                                             "from_number": "+15005550006"})
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["provider"] == "twilio" and s["configured"] is True
    assert s["twilio"] == {"account_sid": TW_SID, "token_hint": "••••" + TW_TOKEN[-4:], "from_number": "+15005550006"}
    assert TW_TOKEN not in admin.get("/api/settings/sms").text

    inv = _bill(admin)
    r = admin.post(f"/api/sms/invoice/{inv}", json={"phone": "91234 56780", "message": "Bill SLT/0001"})
    assert r.status_code == 200 and r.json() == {"to": "+919123456780", "provider": "twilio", "id": "SM123", "status": "queued"}
    call = gateway[-1]
    assert call["url"] == f"https://api.twilio.com/2010-04-01/Accounts/{TW_SID}/Messages.json"
    assert call["form"] == {"To": "+919123456780", "From": "+15005550006", "Body": "Bill SLT/0001"}
    assert call["headers"]["authorization"] == "Basic " + base64.b64encode(f"{TW_SID}:{TW_TOKEN}".encode()).decode()

    # Messaging Service SID goes in its own field; blank token keeps the saved one
    mg = "MG" + "b2" * 16
    admin.put("/api/settings/sms", json={"provider": "twilio", "account_sid": TW_SID, "from_number": mg}).raise_for_status()
    admin.post("/api/settings/sms/test", json={"phone": "9876543210"}).raise_for_status()
    assert gateway[-1]["form"]["MessagingServiceSid"] == mg and "From" not in gateway[-1]["form"]

    bad = admin.put("/api/settings/sms", json={"provider": "twilio", "account_sid": "not-a-sid", "from_number": "+15005550006"})
    assert bad.status_code == 422
    admin.delete("/api/settings/sms")


@pytest.mark.parametrize("code,expect", [(21608, "verified numbers"), (21408, "Geo permissions"), (20003, "Auth Token")])
def test_twilio_errors_explained(admin, monkeypatch, code, expect):
    def boom(req, timeout):
        body = io.BytesIO(json.dumps({"code": code, "message": "x", "status": 400}).encode())
        raise urllib.error.HTTPError(req.full_url, 400, "Bad", {}, body)

    monkeypatch.setattr(sms_mod.urllib.request, "urlopen", boom)
    admin.put("/api/settings/sms", json={"provider": "twilio", "account_sid": TW_SID, "auth_token": TW_TOKEN,
                                         "from_number": "+15005550006"}).raise_for_status()
    r = admin.post("/api/settings/sms/test", json={"phone": "9876543210"})
    assert r.status_code == 502 and expect in r.json()["detail"]
    admin.delete("/api/settings/sms")


def test_textbee_limit_error_explained(admin, monkeypatch):
    def boom(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many", {}, None)

    monkeypatch.setattr(sms_mod.urllib.request, "urlopen", boom)
    admin.put("/api/settings/sms", json={"provider": "textbee", "api_key": "tb-key-12345678"}).raise_for_status()
    r = admin.post("/api/settings/sms/test", json={"phone": "9876543210"})
    assert r.status_code == 502 and "limit reached" in r.json()["detail"]
    admin.delete("/api/settings/sms")


def test_staff_can_send_but_not_configure(admin, gateway):
    admin.put("/api/settings/sms", json={"provider": "textbee", "api_key": "tb-key-12345678"}).raise_for_status()
    admin.post("/api/users", json={"username": "staffsms", "password": "staff-pass-1"}).raise_for_status()
    admin.post("/api/auth/logout")
    admin.post("/api/auth/login", json={"username": "staffsms", "password": "staff-pass-1"}).raise_for_status()
    assert admin.get("/api/settings/sms").status_code == 403
    assert admin.post("/api/settings/sms/test", json={"phone": "9876543210"}).status_code == 403
    assert admin.get("/api/sms/status").json() == {"enabled": True}
