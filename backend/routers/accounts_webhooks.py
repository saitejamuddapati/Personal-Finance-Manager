"""
Linked Accounts, Net Worth, and Hardened Bank/UPI Webhook Ingestion Router

Implements raw-body HMAC-SHA256 signature verification, 5-minute replay-window
checks, and atomic idempotency guards for real-time Bank & UPI payment streams.
"""

import hashlib
import hmac
import json
import time
import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from backend.schemas import (
    LinkedAccountCreateRequest, AccountBalanceUpdateRequest,
    UPIWebhookPayload, SimulateUPIRequest,
)
from backend.security import get_current_user, get_db, get_client_ip
from database.db_manager import DatabaseManager
from database.models import AuditLog, User
from finance_engine.net_worth_engine import NetWorthEngine
from finance_engine.transaction_manager import TransactionManager
from utils.crypto import sha256_hex, verify_hmac_sha256

WEBHOOK_REPLAY_WINDOW_SECONDS = 300  # +/- 5 minutes

accounts_router = APIRouter(prefix="/api/v1/accounts", tags=["Accounts & Net Worth"])
webhooks_router = APIRouter(prefix="/api/v1/webhooks", tags=["Bank & UPI Webhooks"])


@accounts_router.get("")
def get_accounts_and_net_worth(
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    return NetWorthEngine(db).get_net_worth_summary(current_user.user_id)


@accounts_router.post("", status_code=status.HTTP_201_CREATED)
def create_linked_account(
    payload: LinkedAccountCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    account, webhook_secret = db.create_linked_account(
        user_id=current_user.user_id,
        account_name=payload.account_name,
        account_type=payload.account_type,
        institution=payload.institution,
        masked_number=payload.masked_number,
        upi_vpa=payload.upi_vpa,
        balance=payload.balance,
        currency=payload.currency,
    )
    NetWorthEngine(db).record_snapshot(current_user.user_id)
    db.log_event(AuditLog(
        log_id="",
        event_type="ACCOUNT_LINKED",
        entity_type="account",
        entity_id=account.account_id,
        user_id=current_user.user_id,
        details={"account_type": payload.account_type, "institution": payload.institution},
        ip_address=get_client_ip(request),
    ))
    return {
        "account": account.to_dict(),
        "webhook_endpoint": f"/api/v1/webhooks/upi/{account.account_id}",
        "webhook_secret": webhook_secret,
        "security_note": "Store this HMAC-SHA256 signing secret securely; it will not be shown again.",
    }


@accounts_router.patch("/{account_id}/balance")
def update_account_balance(
    account_id: str,
    payload: AccountBalanceUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    if not db.update_linked_account_balance(account_id, current_user.user_id, payload.balance):
        raise HTTPException(status_code=404, detail="Account not found.")
    NetWorthEngine(db).record_snapshot(current_user.user_id)
    return {"status": "updated"}


@accounts_router.post("/snapshot")
def take_net_worth_snapshot(
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    return NetWorthEngine(db).record_snapshot(current_user.user_id)


@accounts_router.delete("/{account_id}")
def delete_linked_account(
    account_id: str,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    if not db.delete_linked_account(account_id, current_user.user_id):
        raise HTTPException(status_code=404, detail="Account not found.")
    NetWorthEngine(db).record_snapshot(current_user.user_id)
    return {"status": "deleted"}


@accounts_router.get("/webhook-events")
def list_webhook_events(
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    return {"events": db.get_webhook_events(current_user.user_id)}


@accounts_router.post("/{account_id}/simulate-upi")
def simulate_signed_upi_webhook(
    account_id: str,
    payload: SimulateUPIRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    """
    Executes an authentic HMAC-SHA256 signed UPI payment event pipeline for this user's
    linked account so end-to-end auto-ingestion, idempotency, and balance updates can be tested.
    """
    acct_info = db.get_linked_account_webhook_secret(account_id)
    if not acct_info or acct_info["user_id"] != current_user.user_id:
        raise HTTPException(status_code=404, detail="Linked account not found.")

    event_id = f"upi_evt_{uuid.uuid4().hex[:16]}"
    utr = f"UTR{int(time.time())}{uuid.uuid4().hex[:4].upper()}"
    webhook_body = {
        "event_id": event_id,
        "utr_rrn": utr,
        "amount": payload.amount,
        "transaction_type": payload.transaction_type,
        "merchant": payload.merchant,
        "description": f"UPI/{utr}/{payload.merchant}/{payload.payee_vpa or 'upi'}",
        "payee_vpa": payload.payee_vpa,
        "payment_rail": "UPI",
        "currency": acct_info["currency"],
        "tx_date": date.today().isoformat(),
        "provider": "upi_simulator",
    }
    raw_bytes = json.dumps(webhook_body, separators=(",", ":")).encode("utf-8")
    sig = hmac.new(acct_info["secret"].encode("utf-8"), raw_bytes, hashlib.sha256).hexdigest()

    result = _process_verified_upi_payload(
        db=db,
        user_id=current_user.user_id,
        account_id=account_id,
        raw_body=raw_bytes,
        parsed=UPIWebhookPayload(**webhook_body),
        client_ip=get_client_ip(request),
    )
    result["hmac_signature_preview"] = f"sha256={sig[:16]}..."
    return result


def _process_verified_upi_payload(
    db: DatabaseManager,
    user_id: str,
    account_id: str,
    raw_body: bytes,
    parsed: UPIWebhookPayload,
    client_ip: str,
):
    idempotency_key = parsed.utr_rrn or parsed.event_id
    payload_hash = hashlib.sha256(raw_body).hexdigest()

    recorded_event_id = db.record_webhook_event_if_new(
        user_id=user_id,
        account_id=account_id,
        provider=parsed.provider,
        idempotency_key=idempotency_key,
        payload_hash=payload_hash,
    )
    if not recorded_event_id:
        return {"status": "ignored", "reason": "Duplicate idempotency_key already processed", "idempotency_key": idempotency_key}

    try:
        tm = TransactionManager(db)
        tx = tm.add_manual_transaction(
            user_id=user_id,
            tx_date=parsed.tx_date or date.today(),
            description=parsed.description,
            amount=parsed.amount,
            transaction_type=parsed.transaction_type,
            merchant=parsed.merchant,
            currency=parsed.currency,
            payment_rail=parsed.payment_rail,
            upi_vpa=parsed.payee_vpa or parsed.payer_vpa,
            account_id=account_id,
            source_type="upi_webhook",
            external_tx_id=idempotency_key,
        )
        db.finalize_webhook_event(recorded_event_id, "processed", transaction_hash=tx.transaction_hash)
        db.log_event(AuditLog(
            log_id="",
            event_type="UPI_WEBHOOK_PROCESSED",
            entity_type="transaction",
            entity_id=tx.transaction_hash,
            user_id=user_id,
            details={"provider": parsed.provider, "rail": parsed.payment_rail, "amount": parsed.amount},
            ip_address=client_ip,
        ))
        return {
            "status": "processed",
            "event_id": recorded_event_id,
            "idempotency_key": idempotency_key,
            "transaction": tx.to_dict(),
        }
    except Exception as e:
        db.finalize_webhook_event(recorded_event_id, "failed", error_message=str(e))
        raise HTTPException(status_code=500, detail="Webhook processing error")


@webhooks_router.post("/upi/{account_id}")
async def receive_bank_upi_webhook(
    account_id: str,
    request: Request,
    x_signature: Optional[str] = Header(default=None),
    x_timestamp: Optional[str] = Header(default=None),
    db: DatabaseManager = Depends(get_db),
):
    """
    Production inbound Bank/UPI Webhook endpoint:
    1. Reads exact raw bytes before JSON parsing.
    2. Validates X-Timestamp within +/- 5 minutes (replay attack defense).
    3. Verifies X-Signature via constant-time HMAC-SHA256.
    4. Enforces atomic idempotency via webhook_events UNIQUE(user_id, idempotency_key).
    """
    if not x_signature or not x_timestamp:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing webhook signature or timestamp headers.")

    try:
        ts = int(x_timestamp)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid X-Timestamp header.")

    if abs(int(time.time()) - ts) > WEBHOOK_REPLAY_WINDOW_SECONDS:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Webhook timestamp outside replay window.")

    acct_info = db.get_linked_account_webhook_secret(account_id)
    if not acct_info or not acct_info.get("secret"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown or inactive account webhook target.")

    raw_body = await request.body()
    if not verify_hmac_sha256(acct_info["secret"], raw_body, x_signature):
        db.log_event(AuditLog(
            log_id="",
            event_type="WEBHOOK_SIGNATURE_FAILED",
            entity_type="account",
            entity_id=account_id,
            user_id=acct_info["user_id"],
            details={"reason": "hmac_mismatch"},
            ip_address=get_client_ip(request),
        ))
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook HMAC signature.")

    try:
        payload_dict = json.loads(raw_body.decode("utf-8"))
        parsed = UPIWebhookPayload(**payload_dict)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Invalid webhook payload: {e}")

    return _process_verified_upi_payload(
        db=db,
        user_id=acct_info["user_id"],
        account_id=account_id,
        raw_body=raw_body,
        parsed=parsed,
        client_ip=get_client_ip(request),
    )
