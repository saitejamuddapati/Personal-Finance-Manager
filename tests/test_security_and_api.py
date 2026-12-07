"""
Rigorous Security, Multi-Tenant Isolation, Auth, Rate-Limit, and Bank/UPI Webhook Tests
"""

import hashlib
import hmac
import json
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import database.db_manager as db_mod
from backend.main import create_app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_finance.db"
    monkeypatch.setenv("DB_PATH", str(test_db))
    monkeypatch.setenv("JWT_SECRET_KEY", "test-jwt-secret-key-at-least-32-chars-long-999")
    monkeypatch.setenv("ENCRYPTION_KEY", "test-enc-master-key-at-least-32-chars-long-999")
    db_mod._db_manager_instance = None
    app = create_app(rate_limit_enabled=False)
    with TestClient(app) as c:
        yield c
    db_mod._db_manager_instance = None


def _register(client: TestClient, username: str, password: str = "StrongPass!2026"):
    res = client.post("/api/v1/auth/register", json={"username": username, "password": password})
    assert res.status_code == 201, res.text
    return res.json()


def test_security_headers_present(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert "no-store" in res.headers["Cache-Control"]
    assert "Content-Security-Policy" in res.headers


def test_password_policy_and_auth_failures(client: TestClient):
    # Weak password rejected
    res = client.post("/api/v1/auth/register", json={"username": "alice1", "password": "weak"})
    assert res.status_code == 422

    # Register valid user
    _register(client, "alice_sec", "StrongPass!2026")

    # Unauthenticated access blocked
    assert client.get("/api/v1/transactions").status_code == 401

    # Tampered JWT blocked
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401


def test_brute_force_lockout_and_session_revocation(client: TestClient):
    _register(client, "bob_lock", "StrongPass!2026")

    # 5 failed logins trigger lockout
    for i in range(5):
        r = client.post("/api/v1/auth/login", json={"username": "bob_lock", "password": "WrongPassword!1"})
        if i < 4:
            assert r.status_code == 401
        else:
            assert r.status_code == 423

    # Even right password blocked while locked
    r_locked = client.post("/api/v1/auth/login", json={"username": "bob_lock", "password": "StrongPass!2026"})
    assert r_locked.status_code == 423


def test_refresh_token_rotation_and_logout_all(client: TestClient):
    reg = _register(client, "carol_rot", "StrongPass!2026")
    access1 = reg["access_token"]
    refresh1 = reg["refresh_token"]

    # Refresh rotates token
    r_ref = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
    assert r_ref.status_code == 200
    refresh2 = r_ref.json()["refresh_token"]
    assert refresh2 != refresh1

    # Old refresh token cannot be replayed
    r_replay = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
    assert r_replay.status_code == 401

    # Logout all bumps token_version -> active access token rejected immediately
    r_out = client.post("/api/v1/auth/logout-all", headers={"Authorization": f"Bearer {access1}"})
    assert r_out.status_code == 200
    r_me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access1}"})
    assert r_me.status_code == 401


def test_strict_multi_tenant_isolation_and_no_idor(client: TestClient):
    user_a = _register(client, "tenant_a", "StrongPass!2026")
    user_b = _register(client, "tenant_b", "StrongPass!2026")
    hdr_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    hdr_b = {"Authorization": f"Bearer {user_b['access_token']}"}

    # Tenant A uploads CSV + creates budget + creates transaction
    csv_bytes = b"date,description,debit,credit,category\n2026-04-01,Salary,,100000,Income\n2026-04-02,Swiggy Dinner,500,,Food & Dining\n"
    up_a = client.post("/api/v1/transactions/upload", headers=hdr_a, files={"file": ("stmt.csv", csv_bytes, "text/csv")})
    assert up_a.status_code == 200
    assert up_a.json()["processed_count"] == 2

    # Tenant B uploads exact same CSV -> must NOT collide on primary key or overwrite Tenant A
    up_b = client.post("/api/v1/transactions/upload", headers=hdr_b, files={"file": ("stmt.csv", csv_bytes, "text/csv")})
    assert up_b.status_code == 200
    assert up_b.json()["processed_count"] == 2

    txs_a = client.get("/api/v1/transactions", headers=hdr_a).json()["transactions"]
    txs_b = client.get("/api/v1/transactions", headers=hdr_b).json()["transactions"]
    assert len(txs_a) == 2
    assert len(txs_b) == 2
    assert {t["transaction_hash"] for t in txs_a}.isdisjoint({t["transaction_hash"] for t in txs_b})

    # Tenant B cannot edit or delete Tenant A's transaction (IDOR defense)
    target_hash = txs_a[0]["transaction_hash"]
    assert client.patch(f"/api/v1/transactions/{target_hash}", headers=hdr_b, json={"category": "Hacked"}).status_code == 404
    assert client.delete(f"/api/v1/transactions/{target_hash}", headers=hdr_b).status_code == 404

    # Tenant B creates a budget in Food & Dining; must NOT count Tenant A's Food & Dining spend!
    client.post("/api/v1/budgets", headers=hdr_b, json={"category": "Food & Dining", "amount": 1000})
    client.post("/api/v1/transactions", headers=hdr_a, json={
        "date": "2026-04-05", "description": "Steakhouse", "amount": 9000, "transaction_type": "debit", "category": "Food & Dining"
    })
    b_status = client.get("/api/v1/budgets", headers=hdr_b).json()["budgets"]
    assert len(b_status) == 1
    assert b_status[0]["spent_amount"] == 500.0  # Only Tenant B's 500, NOT Tenant A's 9500!


def test_csv_formula_injection_and_upload_validation(client: TestClient):
    user = _register(client, "csv_sec", "StrongPass!2026")
    hdr = {"Authorization": f"Bearer {user['access_token']}"}

    # Disallowed extension blocked
    bad = client.post("/api/v1/transactions/upload", headers=hdr, files={"file": ("evil.exe", b"MZ", "application/octet-stream")})
    assert bad.status_code == 400

    # Formula injection in description sanitized on CSV export
    client.post("/api/v1/transactions", headers=hdr, json={
        "date": "2026-04-10", "description": "=CMD|'/C calc'!A0", "amount": 250, "transaction_type": "debit"
    })
    exp = client.get("/api/v1/transactions/export/csv", headers=hdr)
    assert exp.status_code == 200
    assert "'=CMD" in exp.text


def test_upi_webhook_hmac_replay_and_idempotency(client: TestClient):
    user = _register(client, "upi_user", "StrongPass!2026")
    hdr = {"Authorization": f"Bearer {user['access_token']}"}

    # Link UPI account
    acct_res = client.post("/api/v1/accounts", headers=hdr, json={
        "account_name": "HDFC UPI",
        "account_type": "upi",
        "institution": "HDFC Bank",
        "upi_vpa": "upiuser@okhdfcbank",
        "balance": 10000.0,
    })
    assert acct_res.status_code == 201
    acct_id = acct_res.json()["account"]["account_id"]
    secret = acct_res.json()["webhook_secret"]

    payload = {
        "event_id": "evt_upi_001",
        "utr_rrn": "UTR41234567890",
        "amount": 450.0,
        "transaction_type": "debit",
        "merchant": "Zomato",
        "description": "UPI/UTR41234567890/Zomato/zomato@okicici",
        "payee_vpa": "zomato@okicici",
        "payment_rail": "UPI",
        "currency": "INR",
    }
    raw_body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    ts_now = str(int(time.time()))
    valid_sig = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()

    # 1. Invalid HMAC rejected
    r_bad_sig = client.post(
        f"/api/v1/webhooks/upi/{acct_id}",
        content=raw_body,
        headers={"Content-Type": "application/json", "X-Signature": "deadbeef", "X-Timestamp": ts_now},
    )
    assert r_bad_sig.status_code == 401

    # 2. Stale timestamp (>5 mins) rejected
    stale_ts = str(int(time.time()) - 600)
    r_stale = client.post(
        f"/api/v1/webhooks/upi/{acct_id}",
        content=raw_body,
        headers={"Content-Type": "application/json", "X-Signature": valid_sig, "X-Timestamp": stale_ts},
    )
    assert r_stale.status_code == 401

    # 3. Valid signed webhook succeeds and updates balance (10000 - 450 = 9550)
    r_ok = client.post(
        f"/api/v1/webhooks/upi/{acct_id}",
        content=raw_body,
        headers={"Content-Type": "application/json", "X-Signature": f"sha256={valid_sig}", "X-Timestamp": ts_now},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == "processed"

    # 4. Duplicate retry with same idempotency key is safely ignored (no double debit!)
    r_dup = client.post(
        f"/api/v1/webhooks/upi/{acct_id}",
        content=raw_body,
        headers={"Content-Type": "application/json", "X-Signature": valid_sig, "X-Timestamp": ts_now},
    )
    assert r_dup.status_code == 200
    assert r_dup.json()["status"] == "ignored"

    nw = client.get("/api/v1/accounts", headers=hdr).json()
    assert nw["net_worth"] == 9550.0


def test_rate_limiter_enforced(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "rl.db"))
    monkeypatch.setenv("JWT_SECRET_KEY", "test-jwt-secret-key-at-least-32-chars-long-999")
    monkeypatch.setenv("ENCRYPTION_KEY", "test-enc-master-key-at-least-32-chars-long-999")
    db_mod._db_manager_instance = None
    app = create_app(rate_limit_enabled=True)
    with TestClient(app) as c:
        statuses = [c.post("/api/v1/auth/login", json={"username": "x", "password": "y"}).status_code for _ in range(22)]
        assert 429 in statuses
    db_mod._db_manager_instance = None


def test_all_frontend_api_gateway_routes_and_security(client: TestClient):
    """Verify every API route called by the React frontend, CORS preflight, JSON 404s, and 401 auth gates."""
    # 1. Public health check & JSON 404 on unknown /api/v1/* (never HTML fallback)
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    missing = client.get("/api/v1/does-not-exist")
    assert missing.status_code == 404
    assert "application/json" in missing.headers.get("content-type", "")

    # 2. CORS preflight for Vite dev server origin
    pre = client.options(
        "/api/v1/auth/login",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert pre.status_code == 200
    assert pre.headers.get("access-control-allow-origin") == "http://localhost:5173"

    # 3. Every private endpoint rejects unauthenticated requests with 401
    private_gets = [
        "/api/v1/auth/me",
        "/api/v1/auth/security-checklist",
        "/api/v1/auth/sessions",
        "/api/v1/auth/audit-logs",
        "/api/v1/transactions",
        "/api/v1/transactions/categories",
        "/api/v1/analytics/overview",
        "/api/v1/analytics/cashflow-sankey",
        "/api/v1/analytics/forecast",
        "/api/v1/analytics/behavior-profile",
        "/api/v1/analytics/daily-pattern",
        "/api/v1/analytics/merchants",
        "/api/v1/analytics/top-expenses",
        "/api/v1/analytics/report",
        "/api/v1/budgets",
        "/api/v1/subscriptions",
        "/api/v1/anomalies",
        "/api/v1/goals",
        "/api/v1/accounts",
        "/api/v1/accounts/webhook-events",
        "/api/v1/ai/insights",
        "/api/v1/ai/chat/history",
    ]
    for path in private_gets:
        assert client.get(path).status_code == 401, f"Expected 401 for unauthenticated {path}"

    # 4. Authenticated round-trip across every frontend endpoint
    user = _register(client, "gateway_user", "StrongPass!2026")
    hdr = {"Authorization": f"Bearer {user['access_token']}"}
    assert client.post("/api/v1/transactions/nl", headers=hdr, json={"text": "zomato 450 upi", "save": True}).status_code == 200

    for path in private_gets:
        resp = client.get(path, headers=hdr)
        assert resp.status_code == 200, f"Expected 200 for {path}, got {resp.status_code}: {resp.text}"
        assert "application/json" in resp.headers.get("content-type", "")

    # 5. Double-slash / invalid /api/v1/api/v1 fails cleanly with 404 JSON
    assert client.get("/api/v1/api/v1/budgets", headers=hdr).status_code == 404
    assert client.get("/api/v1/transactions/export/csv", headers=hdr).status_code == 200
    assert client.get("/api/v1/analytics/report/pdf", headers=hdr).status_code == 200
