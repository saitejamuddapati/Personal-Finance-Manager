# Aurelia — AI Personal Finance Manager (FastAPI + React v2.0)

An institutional-grade, multi-tenant AI Personal Finance Management platform featuring a **FastAPI** REST/SSE backend, a modern **React 18 + TypeScript + Tailwind CSS** dashboard, **Groq LPU** streaming AI financial copilot, **ML analytics** (Prophet forecasting, Isolation Forest anomalies, KMeans behavior profiling), and **HMAC-SHA256 Bank/UPI webhook ingestion**.

---

## Architecture Overview

- **Backend (`backend/`)**: Modular FastAPI v2.0 API (`/api/v1/*`) with JWT access tokens, rotating refresh sessions, sliding-window rate limiting, OWASP security headers, and strict multi-tenant SQLite WAL isolation.
- **Frontend (`frontend/`)**: Modern React + TypeScript + Vite + Tailwind CSS + Recharts UI with Obsidian Dark & Crisp Alabaster Light themes, tabular numbers, natural-language quick entry (`"zomato 450 upi"`), and real-time Groq SSE streaming chat.
- **AI Engine (`agents/`)**: Pooled `httpx` Groq client routing fast extraction/classification to `llama-3.1-8b-instant` and financial advisory/streaming to `llama-3.3-70b-versatile`.
- **Financial & ML Engines (`finance_engine/`, `ml_models/`)**: Transaction lineage & deduplication, period-aware budgets, subscription auto-detection, Z-score + Isolation Forest anomalies, Prophet spending forecasts, KMeans persona profiling, Goals Engine, Net Worth tracker, and PDF statement export.

---

## Security Controls Enforced

1. **PBKDF2-HMAC-SHA256 (600,000 iterations + per-user 32-byte random salt)** with constant-time `hmac.compare_digest` verification and transparent re-hash upgrade on login.
2. **Short-lived Access JWT (15m) + HttpOnly Rotating Refresh Tokens** tracked in `user_sessions`, plus immediate `token_version` invalidation on password change or "Revoke All Sessions".
3. **Server-Side Brute-Force Protection**: 5 failed logins lock the account for 15 minutes in SQLite (`locked_until`), plus timing-equalized dummy hashing on unknown usernames.
4. **Strict Multi-Tenant Isolation**: User identity is derived exclusively from the verified JWT (`Depends(get_current_user)`). Every SQL query, view (`budget_status`, `monthly_spending`), update, and delete filters by `user_id`. Transaction hashes include `user_id` to prevent cross-tenant collisions.
5. **Rate Limiting & OWASP Headers**: Sliding-window per-IP/route rate limiting (`429 Retry-After`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `CSP`, and `Cache-Control: no-store` on `/api/*`.
6. **Field-Level Encryption**: UPI VPAs and per-account webhook signing secrets are encrypted at rest with Fernet (AES-128-CBC + HMAC-SHA256 via HKDF).
7. **Bank & UPI Webhook Security (`/api/v1/webhooks/upi/{account_id}`)**:
   - Raw-body HMAC-SHA256 signature verification (`X-Signature`) before JSON parsing.
   - Replay attack prevention (`X-Timestamp` must be within ±5 minutes).
   - Atomic `idempotency_key` (`utr_rrn` / `event_id`) uniqueness in `webhook_events` to guarantee retries never double-debit or double-credit.
8. **Upload & Export Defense**: UUID temp filenames (zero path traversal), 25 MB upload cap, extension validation, and CSV formula-injection (`=`, `+`, `-`, `@`) escaping.
9. **Audit Trail & Password-Gated Wipe**: Full security/financial `audit_logs` and password-verified ledger wipe.

---

## Running the Project

### 1. Start the FastAPI Backend (also serves built `frontend/dist` at `http://localhost:8000`)
```powershell
cd ai_finance_manager
.\venv\Scripts\uvicorn.exe backend.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Or Run React Vite Dev Server alongside FastAPI (Hot Reload)
```powershell
cd ai_finance_manager\frontend
npm run dev
# Opens http://localhost:5173 (proxied automatically to http://127.0.0.1:8000/api)
```

### 3. Deploy on Vercel
1. Import your GitHub repository in Vercel (root directory: repository root).
2. Vercel uses [vercel.json](vercel.json) automatically to build `frontend/dist` (`React + Vite`) and deploy `api/index.py` (`FastAPI` serverless function).
3. Configure these Environment Variables in **Vercel Dashboard -> Settings -> Environment Variables**:
   - `GROQ_API_KEY` — your Groq API key for AI Financial Advisor
   - `JWT_SECRET_KEY` — 32+ random characters for signing session tokens
   - `ENCRYPTION_KEY` — 32+ random characters for encrypting linked account & UPI secrets

### 4. Run the Full Security & Functional Test Suite
```powershell
pip install -r requirements-dev.txt
.\ai_finance_manager\venv\Scripts\pytest.exe ai_finance_manager\tests -v
```
