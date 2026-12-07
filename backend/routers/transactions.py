"""
Transactions, CSV/Excel Upload, NL Quick Entry, and Safe Export Router
"""

import csv
import io
import tempfile
import uuid
from datetime import date
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse

from agents.assistant_service import FinanceAssistantService
from backend.schemas import TransactionCreateRequest, TransactionUpdateRequest, NLTransactionRequest
from backend.security import get_current_user, get_db, get_client_ip
from database.db_manager import DatabaseManager
from database.models import AuditLog, User
from finance_engine.transaction_manager import TransactionManager
from utils.normalizer import DataNormalizer

router = APIRouter(prefix="/api/v1/transactions", tags=["Transactions"])

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}
MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB


@router.get("")
def list_transactions(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    category: Optional[str] = None,
    transaction_type: Optional[str] = Query(None, pattern="^(debit|credit|transfer)$"),
    payment_rail: Optional[str] = None,
    search: Optional[str] = Query(None, max_length=100),
    include_duplicates: bool = False,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    tm = TransactionManager(db)
    txs = tm.get_transactions(
        user_id=current_user.user_id,
        start_date=start_date,
        end_date=end_date,
        category=category,
        transaction_type=transaction_type,
        payment_rail=payment_rail,
        search=search,
        include_duplicates=include_duplicates,
        limit=limit,
        offset=offset,
    )
    return {
        "transactions": [t.to_dict() for t in txs],
        "count": len(txs),
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    if payload.account_id and not db.get_linked_account(payload.account_id, current_user.user_id):
        raise HTTPException(status_code=404, detail="Linked account not found.")

    tm = TransactionManager(db)
    tx = tm.add_manual_transaction(
        user_id=current_user.user_id,
        tx_date=payload.date,
        description=payload.description,
        amount=payload.amount,
        transaction_type=payload.transaction_type,
        category=payload.category,
        merchant=payload.merchant,
        currency=payload.currency,
        payment_rail=payload.payment_rail,
        upi_vpa=payload.upi_vpa,
        account_id=payload.account_id,
        source_type="manual",
        notes=payload.notes,
    )
    db.log_event(AuditLog(
        log_id="",
        event_type="TRANSACTION_CREATED",
        entity_type="transaction",
        entity_id=tx.transaction_hash,
        user_id=current_user.user_id,
        details={"amount": tx.amount, "category": tx.category, "rail": tx.payment_rail},
        ip_address=get_client_ip(request),
    ))
    return {"transaction": tx.to_dict()}


@router.post("/nl")
async def parse_or_create_nl_transaction(
    payload: NLTransactionRequest,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    """Natural language quick-entry (e.g., 'zomato 450 upi' or 'salary 85000 credit')."""
    if payload.account_id and not db.get_linked_account(payload.account_id, current_user.user_id):
        raise HTTPException(status_code=404, detail="Linked account not found.")

    assistant = FinanceAssistantService(db)
    parsed = await assistant.parse_nl_transaction_ai(payload.text)
    if parsed["amount"] <= 0:
        raise HTTPException(status_code=400, detail="Could not detect a valid transaction amount in your text.")

    if not payload.save:
        return {"parsed": parsed, "saved": False}

    tm = TransactionManager(db)
    tx = tm.add_manual_transaction(
        user_id=current_user.user_id,
        tx_date=parsed["date"],
        description=parsed["description"],
        amount=parsed["amount"],
        transaction_type=parsed["transaction_type"],
        category=parsed["category"],
        merchant=parsed["merchant"],
        currency=current_user.preferred_currency or "INR",
        payment_rail=parsed["payment_rail"],
        upi_vpa=parsed.get("upi_vpa"),
        account_id=payload.account_id,
        source_type="nl_quick_entry",
    )
    return {"parsed": parsed, "saved": True, "transaction": tx.to_dict()}


@router.post("/upload")
async def upload_statement(
    request: Request,
    file: UploadFile = File(...),
    account_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only .csv, .xlsx, and .xls files are allowed.")

    if account_id and not db.get_linked_account(account_id, current_user.user_id):
        raise HTTPException(status_code=404, detail="Linked account not found.")

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds 25 MB limit.")

    # Use strictly generated UUID filename inside writable temp directory (local + Vercel /tmp)
    temp_dir = Path(tempfile.gettempdir()) / "aurelia_uploads"
    temp_dir.mkdir(parents=True, exist_ok=True)
    safe_temp_path = temp_dir / f"{uuid.uuid4()}{ext}"

    try:
        safe_temp_path.write_bytes(content)
        tm = TransactionManager(db)
        upload_id, count, errors = tm.process_file(
            str(safe_temp_path),
            user_id=current_user.user_id,
            currency=current_user.preferred_currency or "INR",
            account_id=account_id,
        )
        db.log_event(AuditLog(
            log_id="",
            event_type="FILE_UPLOADED",
            entity_type="upload",
            entity_id=upload_id,
            user_id=current_user.user_id,
            details={"filename": Path(file.filename).name, "count": count, "error_count": len(errors)},
            ip_address=get_client_ip(request),
        ))
        return {
            "upload_id": upload_id,
            "processed_count": count,
            "error_count": len(errors),
            "errors": errors[:20],
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to process statement: {str(e)}")
    finally:
        safe_temp_path.unlink(missing_ok=True)


@router.post("/load-sample")
def load_sample_dataset(
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    sample_path = Path(__file__).resolve().parents[2] / "transactions_1.csv"
    if not sample_path.exists():
        sample_path = Path(__file__).resolve().parents[2] / "sample_transactions.csv"
    if not sample_path.exists():
        raise HTTPException(status_code=404, detail="Sample dataset file not found.")

    tm = TransactionManager(db)
    upload_id, count, errors = tm.process_file(
        str(sample_path),
        user_id=current_user.user_id,
        currency=current_user.preferred_currency or "INR",
    )
    return {"upload_id": upload_id, "processed_count": count, "errors": errors[:10]}


@router.get("/categories")
def get_categories(current_user: User = Depends(get_current_user), db: DatabaseManager = Depends(get_db)):
    tm = TransactionManager(db)
    return {"categories": tm.get_categories(current_user.user_id)}


@router.get("/uploads")
def get_uploads(current_user: User = Depends(get_current_user), db: DatabaseManager = Depends(get_db)):
    return {"uploads": db.get_user_uploads(current_user.user_id)}


@router.get("/export/csv")
def export_transactions_csv(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    category: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    txs = db.get_transactions(
        user_id=current_user.user_id,
        start_date=start_date,
        end_date=end_date,
        category=category,
        include_duplicates=False,
    )
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Description", "Merchant", "Category", "Type", "Payment Rail", "Amount", "Currency"])
    for t in txs:
        writer.writerow([
            t.date.isoformat(),
            DataNormalizer.sanitize_csv_cell(t.description),
            DataNormalizer.sanitize_csv_cell(t.merchant or ""),
            DataNormalizer.sanitize_csv_cell(t.category or "Other"),
            t.transaction_type,
            t.payment_rail,
            f"{t.amount:.2f}",
            t.currency,
        ])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="transactions_export.csv"'},
    )


@router.patch("/{tx_hash}")
def update_transaction(
    tx_hash: str,
    payload: TransactionUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    updated = db.update_transaction(
        transaction_hash=tx_hash,
        user_id=current_user.user_id,
        category=payload.category,
        description=payload.description,
        amount=payload.amount,
        merchant=payload.merchant,
        notes=payload.notes,
        reason=payload.reason,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Transaction not found.")

    db.log_event(AuditLog(
        log_id="",
        event_type="TRANSACTION_UPDATED",
        entity_type="transaction",
        entity_id=tx_hash,
        user_id=current_user.user_id,
        details={"category": payload.category, "reason": payload.reason},
        ip_address=get_client_ip(request),
    ))
    return {"transaction": updated.to_dict()}


@router.get("/{tx_hash}/versions")
def get_transaction_versions(
    tx_hash: str,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    if not db.get_transaction(tx_hash, current_user.user_id):
        raise HTTPException(status_code=404, detail="Transaction not found.")
    return {"versions": db.get_transaction_versions(tx_hash, current_user.user_id)}


@router.delete("/{tx_hash}")
def delete_transaction(
    tx_hash: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    if not db.delete_transaction(tx_hash, current_user.user_id):
        raise HTTPException(status_code=404, detail="Transaction not found.")
    db.log_event(AuditLog(
        log_id="",
        event_type="TRANSACTION_DELETED",
        entity_type="transaction",
        entity_id=tx_hash,
        user_id=current_user.user_id,
        details={},
        ip_address=get_client_ip(request),
    ))
    return {"status": "deleted"}
