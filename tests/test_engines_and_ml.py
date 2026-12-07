"""
End-to-End Functional, ML Models, PDF Report, Goals, Subscriptions, and Groq AI Tests
"""

import sys
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import database.db_manager as db_mod
from agents.llm_client import LLMResponse
from backend.main import create_app


@pytest.fixture()
def authed_client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_func.db"
    monkeypatch.setenv("DB_PATH", str(test_db))
    monkeypatch.setenv("JWT_SECRET_KEY", "test-jwt-secret-key-at-least-32-chars-long-999")
    monkeypatch.setenv("ENCRYPTION_KEY", "test-enc-master-key-at-least-32-chars-long-999")
    db_mod._db_manager_instance = None
    app = create_app(rate_limit_enabled=False)
    with TestClient(app) as c:
        reg = c.post("/api/v1/auth/register", json={"username": "fin_tester", "password": "StrongPass!2026"}).json()
        headers = {"Authorization": f"Bearer {reg['access_token']}"}
        yield c, headers
    db_mod._db_manager_instance = None


def test_full_financial_workflow_and_ml_engines(authed_client):
    c, hdr = authed_client

    # 1. Load sample 43-row dataset
    res_sample = c.post("/api/v1/transactions/load-sample", headers=hdr)
    assert res_sample.status_code == 200
    assert res_sample.json()["processed_count"] >= 20

    # 2. Natural-language quick entry
    res_nl = c.post("/api/v1/transactions/nl", headers=hdr, json={"text": "zomato 480 upi", "save": True})
    assert res_nl.status_code == 200
    assert res_nl.json()["transaction"]["payment_rail"] == "UPI"
    assert res_nl.json()["transaction"]["amount"] == 480.0

    # 3. Overview, Cashflow Sankey, Health Score
    ov = c.get("/api/v1/analytics/overview", headers=hdr).json()
    assert ov["summary"]["total_income"] > 0
    assert ov["summary"]["total_spending"] > 0
    assert 0 <= ov["health_score"]["overall_score"] <= 100

    sankey = c.get("/api/v1/analytics/cashflow-sankey", headers=hdr).json()
    assert sankey["total_income"] > 0

    # 4. ML Behavior Clustering (must NOT crash on single user, and sample 22.9% savings must not be Impulse Spender!)
    beh = c.get("/api/v1/analytics/behavior-profile", headers=hdr).json()
    assert beh["available"] is True
    assert beh["profile_name"] in ("Saver", "Balanced Spender")

    # 5. Forecasting & Day-of-Week & Executive Report (non-flat forecast, non-zero DoW, non-zero report!)
    fc1 = c.get("/api/v1/analytics/forecast?days=30", headers=hdr)
    fc2 = c.get("/api/v1/analytics/forecast?days=14", headers=hdr)
    assert fc1.status_code == 200 and fc2.status_code == 200
    assert fc1.json()["summary"]["forecast_available"] is True
    assert fc1.json()["summary"]["max_daily"] > fc1.json()["summary"]["min_daily"]

    dow = c.get("/api/v1/analytics/daily-pattern", headers=hdr).json()
    assert dow["highest_average"] > 0

    rep = c.get("/api/v1/analytics/report", headers=hdr).json()
    assert rep["summary"]["total_income"] > 0
    assert rep["summary"]["total_spending"] > 0

    # 6. Subscriptions Auto-Detection
    sub_res = c.post("/api/v1/subscriptions/detect", headers=hdr).json()
    assert sub_res["subscription_count"] >= 1

    # 7. Anomaly Detection (must NEVER flag Salary credits as spending anomalies!)
    anom = c.get("/api/v1/anomalies", headers=hdr).json()
    for a in anom["all_anomalies"]:
        tx = a.get("transaction", {})
        assert "salary" not in (tx.get("description") or "").lower()

    # 8. Goals Engine
    g_create = c.post("/api/v1/goals", headers=hdr, json={
        "name": "Emergency Buffer", "target_amount": 100000, "monthly_contribution": 10000
    })
    assert g_create.status_code == 201
    gid = g_create.json()["goal"]["goal_id"]
    g_contrib = c.post(f"/api/v1/goals/{gid}/contribute", headers=hdr, json={"amount": 25000})
    assert g_contrib.status_code == 200
    assert g_contrib.json()["goal"]["current_amount"] == 25000.0

    # 9. PDF Report Download (verify valid PDF header even with INR ₹ currency!)
    pdf_res = c.get("/api/v1/analytics/report/pdf", headers=hdr)
    assert pdf_res.status_code == 200
    assert pdf_res.content[:4] == b"%PDF"

    # 10. Danger Zone Wipe requires password
    bad_wipe = c.request("DELETE", "/api/v1/ai/account-data", headers=hdr, json={
        "password": "WrongPassword!1", "confirmation": "DELETE ALL MY DATA"
    })
    assert bad_wipe.status_code == 403

    ok_wipe = c.request("DELETE", "/api/v1/ai/account-data", headers=hdr, json={
        "password": "StrongPass!2026", "confirmation": "DELETE ALL MY DATA"
    })
    assert ok_wipe.status_code == 200
    assert c.get("/api/v1/transactions", headers=hdr).json()["count"] == 0


def test_groq_ai_chat_endpoint_grounded(authed_client, monkeypatch):
    c, hdr = authed_client
    c.post("/api/v1/transactions/load-sample", headers=hdr)

    # Verify full-history grounding includes January (all 10 Jan rows) and monthly breakdown
    from agents.assistant_service import FinanceAssistantService
    user_id = c.get("/api/v1/auth/me", headers=hdr).json()["user_id"]
    ctx = FinanceAssistantService(db_mod.get_db_manager()).build_grounding_context(
        user_id, "I want all January transactions."
    )
    assert ctx["ledger_span"]["total_count"] == 43
    assert len(ctx["monthly_breakdown"]) == 4
    assert len(ctx["matched_transactions"]) == 10
    assert all(tx["date"].startswith("2026-01-") for tx in ctx["matched_transactions"])
    assert len(ctx["ledger_transactions"]) == 43

    from agents.llm_client import LLMClient
    monkeypatch.setattr(
        LLMClient,
        "achat",
        AsyncMock(return_value=LLMResponse(
            content="Based on your ledger, your total income is ₹6,00,000.00.",
            model="qwen/qwen3.8-27b",
            usage={"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120},
            latency_ms=185.0,
        )),
    )

    chat_res = c.post("/api/v1/ai/chat", headers=hdr, json={"message": "What is my income?"})
    assert chat_res.status_code == 200
    body = chat_res.json()
    assert "6,00,000" in body["answer"]
    assert body["model"] == "qwen/qwen3.8-27b"
