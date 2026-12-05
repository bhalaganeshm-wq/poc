import json

import pytest

from app import sms as sms_mod
from app.sms import normalize_indian_mobile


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
        sent.append({"url": req.full_url, "key": req.get_header("X-api-key"), "body": json.loads(req.data)})
        return FakeResponse({"data": {"success": True, "smsBatchId": "batch-1", "recipientCount": 1}})

    monkeypatch.setattr(sms_mod.urllib.request, "urlopen", fake_urlopen)
    return sent


def test_normalize_indian_mobile():
    assert normalize_indian_mobile("98765 43210") == "+919876543210"
    assert normalize_indian_mobile("09876543210") == "+919876543210"
    assert normalize_indian_mobile("+91-98765-43210") == "+919876543210"
    assert normalize_indian_mobile("12345") == ""
    assert normalize_indian_mobile("5876543210") == ""  # Indian mobiles start 6-9


def test_sms_settings_test_and_invoice_send(admin, gateway):
    assert admin.get("/api/sms/status").json() == {"enabled": False}
    r = admin.post("/api/sms/invoice/1", json={"phone": "9876543210", "message": "hi"})
    assert r.status_code in (400, 404)

    r = admin.put("/api/settings/sms", json={"api_key": "tb-key-12345678", "device_id": "dev123"})
    assert r.json() == {"configured": True, "hint": "••••5678", "device_id": "dev123"}
    assert "tb-key-12345678" not in admin.get("/api/settings/sms").text
    assert admin.get("/api/sms/status").json() == {"enabled": True}

    r = admin.post("/api/settings/sms/test", json={"phone": "98765 43210"})
    assert r.status_code == 200 and r.json()["to"] == "+919876543210"
    assert gateway[-1] == {
        "url": "https://api.textbee.dev/api/v1/gateway/send-sms",
        "key": "tb-key-12345678",
        "body": {"recipients": ["+919876543210"], "message": gateway[-1]["body"]["message"], "deviceId": "dev123"},
    }

    c = admin.post("/api/customers", json={"name": "Sms Buyer", "phone": "9123456780"}).json()["id"]
    p = admin.post("/api/products", json={"name": "Voile", "rate": "90", "gst_rate": "5", "stock_qty": "50"}).json()["id"]
    inv = admin.post("/api/invoices", json={"customer_id": c, "items": [{"product_id": p, "qty": "2"}]}).json()
    r = admin.post(f"/api/sms/invoice/{inv['id']}", json={"phone": "9123456780", "message": "Your bill is ready"})
    assert r.status_code == 200 and r.json()["batch_id"] == "batch-1"
    assert gateway[-1]["body"]["message"] == "Your bill is ready"

    # saving without a new key keeps the old one; clearing device id removes it
    admin.put("/api/settings/sms", json={"device_id": ""}).raise_for_status()
    admin.post("/api/settings/sms/test", json={"phone": "9876543210"}).raise_for_status()
    assert "deviceId" not in gateway[-1]["body"]

    assert admin.post("/api/settings/sms/test", json={"phone": "1234567890"}).status_code == 400
    admin.delete("/api/settings/sms").raise_for_status()
    assert admin.get("/api/sms/status").json() == {"enabled": False}


def test_gateway_error_is_explained(admin, monkeypatch):
    import urllib.error

    def boom(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many", {}, None)

    monkeypatch.setattr(sms_mod.urllib.request, "urlopen", boom)
    admin.put("/api/settings/sms", json={"api_key": "tb-key-12345678"}).raise_for_status()
    r = admin.post("/api/settings/sms/test", json={"phone": "9876543210"})
    assert r.status_code == 502 and "limit reached" in r.json()["detail"]
    admin.delete("/api/settings/sms")


def test_staff_can_send_but_not_configure(admin, gateway):
    admin.put("/api/settings/sms", json={"api_key": "tb-key-12345678"}).raise_for_status()
    admin.post("/api/users", json={"username": "staffsms", "password": "staff-pass-1"}).raise_for_status()
    admin.post("/api/auth/logout")
    admin.post("/api/auth/login", json={"username": "staffsms", "password": "staff-pass-1"}).raise_for_status()
    assert admin.get("/api/settings/sms").status_code == 403
    assert admin.post("/api/settings/sms/test", json={"phone": "9876543210"}).status_code == 403
    assert admin.get("/api/sms/status").json() == {"enabled": True}
