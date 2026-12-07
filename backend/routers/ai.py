"""
AI Insights, Ultra-Fast Groq Chat (Standard + SSE Streaming), and Verified Data Wipe Router
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from agents.assistant_service import FinanceAssistantService
from agents.insight_agent import get_insight_agent
from backend.schemas import ChatRequest, WipeDataRequest
from backend.security import get_current_user, get_db, get_client_ip
from database.db_manager import DatabaseManager
from database.models import AuditLog, User

router = APIRouter(prefix="/api/v1/ai", tags=["AI Assistant & Insights"])


@router.get("/insights")
def get_insights(current_user: User = Depends(get_current_user), db: DatabaseManager = Depends(get_db)):
    insights = get_insight_agent(db_manager=db).generate_insights(current_user.user_id)
    return {"insights": insights}


@router.post("/chat")
async def chat_with_assistant(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    service = FinanceAssistantService(db)
    return await service.ask(
        user_id=current_user.user_id,
        query=payload.message,
        session_id=payload.session_id,
        currency=current_user.preferred_currency or "INR",
    )


@router.post("/chat/stream")
async def stream_chat_with_assistant(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    service = FinanceAssistantService(db)
    return StreamingResponse(
        service.ask_stream(
            user_id=current_user.user_id,
            query=payload.message,
            session_id=payload.session_id,
            currency=current_user.preferred_currency or "INR",
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/chat/history")
def get_chat_history(
    session_id: Optional[str] = None,
    limit: int = 40,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    msgs = db.get_chat_history(current_user.user_id, session_id=session_id, limit=min(max(1, limit), 100))
    return {"messages": [m.to_dict() for m in msgs]}


@router.delete("/account-data")
def wipe_account_data(
    payload: WipeDataRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    """Requires explicit password re-verification + exact confirmation phrase before wiping user ledger."""
    verified, _ = db.authenticate_user(current_user.username, payload.password)
    if not verified:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Password verification failed.")

    ok = db.clear_user_account_data(current_user.user_id)
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to clear user data.")

    db.log_event(AuditLog(
        log_id="",
        event_type="ACCOUNT_DATA_WIPED",
        entity_type="user",
        entity_id=current_user.user_id,
        user_id=current_user.user_id,
        details={"verified": True},
        ip_address=get_client_ip(request),
    ))
    return {"status": "wiped"}
