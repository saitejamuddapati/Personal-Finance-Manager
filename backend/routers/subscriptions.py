"""
Subscriptions & Recurring Payments Router
"""

from fastapi import APIRouter, Depends, HTTPException, status

from backend.schemas import SubscriptionCreateRequest, SubscriptionStatusRequest
from backend.security import get_current_user, get_db
from database.db_manager import DatabaseManager
from database.models import User
from finance_engine.subscription_detector import SubscriptionDetector

router = APIRouter(prefix="/api/v1/subscriptions", tags=["Subscriptions"])


@router.get("")
def get_subscriptions(current_user: User = Depends(get_current_user), db: DatabaseManager = Depends(get_db)):
    detector = SubscriptionDetector(db)
    return detector.get_subscription_summary(current_user.user_id)


@router.post("/detect")
def detect_subscriptions(current_user: User = Depends(get_current_user), db: DatabaseManager = Depends(get_db)):
    detector = SubscriptionDetector(db)
    detected = detector.detect_subscriptions(current_user.user_id)
    saved = detector.save_subscriptions(current_user.user_id, detected)
    summary = detector.get_subscription_summary(current_user.user_id)
    summary["newly_saved"] = saved
    summary["detected_candidates"] = len(detected)
    return summary


@router.post("", status_code=status.HTTP_201_CREATED)
def add_subscription(
    payload: SubscriptionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    detector = SubscriptionDetector(db)
    sub = detector.add_manual_subscription(
        user_id=current_user.user_id,
        merchant=payload.merchant,
        amount=payload.amount,
        frequency=payload.frequency,
        last_charged=payload.last_charged,
        currency=payload.currency,
        category=payload.category,
    )
    return {"subscription": sub.to_dict()}


@router.patch("/{sub_id}")
def update_subscription_status(
    sub_id: str,
    payload: SubscriptionStatusRequest,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    if not SubscriptionDetector(db).update_subscription_status(sub_id, current_user.user_id, payload.status):
        raise HTTPException(status_code=404, detail="Subscription not found.")
    return {"status": "updated"}


@router.delete("/{sub_id}")
def delete_subscription(
    sub_id: str,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    if not SubscriptionDetector(db).delete_subscription(sub_id, current_user.user_id):
        raise HTTPException(status_code=404, detail="Subscription not found.")
    return {"status": "deleted"}
