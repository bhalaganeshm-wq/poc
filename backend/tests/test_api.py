def _setup(admin, customer_state="33", stock=100):
    admin.put("/api/company", json={"name": "Sri Lakshmi Textiles", "state": "Tamil Nadu", "state_code": "33",
                                    "gstin": "33ABCDE1234F1Z7", "invoice_prefix": "SLT"}).raise_for_status()
    c = admin.post("/api/customers", json={"name": "Test Buyer", "state_code": customer_state, "gstin": ""})
    assert c.status_code == 201, c.text
    p = admin.post("/api/products", json={"name": "Cotton Shirting", "hsn_code": "5208", "unit": "m",
                                          "rate": "250", "gst_rate": "5", "stock_qty": str(stock)})
    assert p.status_code == 201, p.text
    return c.json()["id"], p.json()["id"]


def test_health_and_security_headers(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]


def test_requires_login(client):
    assert client.get("/api/customers").status_code == 401


def test_login_sets_httponly_cookie(client):
    r = client.post("/api/auth/login", json={"username": "admin", "password": "admin-pass-123"})
    assert r.status_code == 200
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert "hashed_password" not in r.text


def test_wrong_password_is_throttled(client):
    for _ in range(5):
        assert client.post("/api/auth/login", json={"username": "admin", "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "admin", "password": "admin-pass-123"}).status_code == 429


def test_csrf_header_required(admin):
    r = admin.post("/api/customers", json={"name": "X"}, headers={"X-Requested-With": ""})
    assert r.status_code == 403


def test_staff_cannot_use_admin_routes(admin):
    r = admin.post("/api/users", json={"username": "staff1", "password": "staff-pass-1", "role": "staff"})
    assert r.status_code == 201
    admin.post("/api/auth/logout")
    admin.post("/api/auth/login", json={"username": "staff1", "password": "staff-pass-1"}).raise_for_status()
    assert admin.get("/api/users").status_code == 403
    assert admin.put("/api/company", json={"name": "x", "state_code": "33"}).status_code == 403


def test_invalid_gstin_rejected(admin):
    r = admin.post("/api/customers", json={"name": "Bad", "gstin": "NOTAGSTIN"})
    assert r.status_code == 422


def test_create_intra_state_invoice_and_payments(admin):
    cid, pid = _setup(admin)
    r = admin.post("/api/invoices", json={"customer_id": cid, "invoice_date": "2026-12-01",
                                          "items": [{"product_id": pid, "qty": "10", "discount_pct": "10"}],
                                          "amount_paid": "1000", "payment_mode": "upi"})
    assert r.status_code == 201, r.text
    inv = r.json()
    assert inv["invoice_no"].startswith("SLT/2026-27/")
    assert inv["is_interstate"] is False
    assert inv["cgst_total"] == 56.25 and inv["sgst_total"] == 56.25
    assert inv["grand_total"] == 2363.0 and inv["round_off"] == 0.5
    assert inv["status"] == "partial"
    assert "Two Thousand Three Hundred Sixty Three" in inv["amount_in_words"]

    stock = admin.get(f"/api/products/{pid}").json()["stock_qty"]
    assert stock == 90

    r = admin.post(f"/api/invoices/{inv['id']}/payments", json={"amount": "5000"})
    assert r.status_code == 400  # more than balance
    r = admin.post(f"/api/invoices/{inv['id']}/payments", json={"amount": "1363", "mode": "cash"})
    assert r.json()["status"] == "paid"

    pdf = admin.get(f"/api/invoices/{inv['id']}/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_inter_state_invoice_uses_igst(admin):
    cid, pid = _setup(admin, customer_state="29")
    inv = admin.post("/api/invoices", json={"customer_id": cid, "items": [{"product_id": pid, "qty": "4"}]}).json()
    assert inv["is_interstate"] is True
    assert inv["igst_total"] == 50.0 and inv["cgst_total"] == 0


def test_insufficient_stock_blocked(admin):
    cid, pid = _setup(admin, stock=2)
    r = admin.post("/api/invoices", json={"customer_id": cid, "items": [{"product_id": pid, "qty": "5"}]})
    assert r.status_code == 400
    assert "Not enough stock" in r.json()["detail"]


def test_cancel_restores_stock(admin):
    cid, pid = _setup(admin, stock=20)
    inv = admin.post("/api/invoices", json={"customer_id": cid, "items": [{"product_id": pid, "qty": "5"}]}).json()
    assert admin.get(f"/api/products/{pid}").json()["stock_qty"] == 15
    r = admin.post(f"/api/invoices/{inv['id']}/cancel")
    assert r.json()["status"] == "cancelled"
    assert admin.get(f"/api/products/{pid}").json()["stock_qty"] == 20


def test_list_search_and_dashboard(admin):
    cid, pid = _setup(admin)
    admin.post("/api/invoices", json={"customer_id": cid, "items": [{"product_id": pid, "qty": "1"}]}).raise_for_status()
    page = admin.get("/api/invoices", params={"q": "Test Buyer"}).json()
    assert page["total"] >= 1 and page["items"][0]["customer_name"] == "Test Buyer"
    assert admin.get("/api/customers", params={"q": "%"}).json()["total"] == 0  # wildcard escaped
    d = admin.get("/api/dashboard").json()
    assert len(d["daily_sales"]) == 14 and d["today_sales"] > 0


def test_password_change_invalidates_old_session(admin):
    old_cookie = admin.cookies.get("tb_session")
    r = admin.post("/api/auth/change-password", json={"current_password": "admin-pass-123", "new_password": "new-pass-456"})
    assert r.status_code == 204
    assert admin.get("/api/auth/me").status_code == 200  # new cookie works
    admin.cookies.set("tb_session", old_cookie, path="/api")
    assert admin.get("/api/auth/me").status_code == 401
    # restore for other tests
    admin.cookies.clear()
    admin.post("/api/auth/login", json={"username": "admin", "password": "new-pass-456"}).raise_for_status()
    admin.post(
        "/api/auth/change-password", json={"current_password": "new-pass-456", "new_password": "admin-pass-123"}
    ).raise_for_status()
