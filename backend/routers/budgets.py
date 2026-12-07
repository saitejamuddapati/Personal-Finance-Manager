"""
Budgets Management Router
"""

from fastapi import APIRouter, Depends, HTTPException, status

from backend.schemas import BudgetCreateRequest, BudgetUpdateRequest
from backend.security import get_current_user, get_db
from database.db_manager import DatabaseManager
from database.models import User
from finance_engine.budget_engine import BudgetEngine

router = APIRouter(prefix="/api/v1/budgets", tags=["Budgets"])


@router.get("")
def list_budgets(current_user: User = Depends(get_current_user), db: DatabaseManager = Depends(get_db)):
    engine = BudgetEngine(db)
    return {
        "budgets": engine.get_budget_status(current_user.user_id),
        "alerts": engine.check_budget_alerts(current_user.user_id),
        "recommendations": engine.get_budget_recommendations(current_user.user_id),
        "forecasts": engine.get_spending_forecast_vs_budget(current_user.user_id),
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_budget(
    payload: BudgetCreateRequest,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    engine = BudgetEngine(db)
    budget_id = engine.create_budget(
        user_id=current_user.user_id,
        category=payload.category,
        amount=payload.amount,
        period=payload.period,
        alert_threshold=payload.alert_threshold,
        currency=payload.currency,
        notes=payload.notes,
    )
    if not budget_id:
        raise HTTPException(status_code=400, detail="Could not create budget.")
    return {"budget_id": budget_id}


@router.patch("/{budget_id}")
def update_budget(
    budget_id: str,
    payload: BudgetUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    ok = BudgetEngine(db).update_budget(
        budget_id,
        current_user.user_id,
        amount=payload.amount,
        alert_threshold=payload.alert_threshold,
        period=payload.period,
        is_active=payload.is_active,
        notes=payload.notes,
    )
    if not ok:
        raise HTTPException(status_code=404, detail="Budget not found.")
    return {"status": "updated"}


@router.delete("/{budget_id}")
def delete_budget(
    budget_id: str,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    if not BudgetEngine(db).delete_budget(budget_id, current_user.user_id):
        raise HTTPException(status_code=404, detail="Budget not found.")
    return {"status": "deleted"}
