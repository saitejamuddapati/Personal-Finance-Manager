"""
Savings Goals Router
"""

from fastapi import APIRouter, Depends, HTTPException, status

from backend.schemas import GoalCreateRequest, GoalContributeRequest
from backend.security import get_current_user, get_db
from database.db_manager import DatabaseManager
from database.models import User
from finance_engine.goals_engine import GoalsEngine

router = APIRouter(prefix="/api/v1/goals", tags=["Goals"])


@router.get("")
def list_goals(current_user: User = Depends(get_current_user), db: DatabaseManager = Depends(get_db)):
    return {"goals": GoalsEngine(db).list_goals(current_user.user_id)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_goal(
    payload: GoalCreateRequest,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    goal = GoalsEngine(db).create_goal(
        user_id=current_user.user_id,
        name=payload.name,
        target_amount=payload.target_amount,
        current_amount=payload.current_amount,
        monthly_contribution=payload.monthly_contribution,
        category=payload.category,
        currency=payload.currency,
        target_date=payload.target_date,
        priority=payload.priority,
    )
    return {"goal": goal.to_dict()}


@router.post("/{goal_id}/contribute")
def contribute_to_goal(
    goal_id: str,
    payload: GoalContributeRequest,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    updated = GoalsEngine(db).contribute(goal_id, current_user.user_id, payload.amount)
    if not updated:
        raise HTTPException(status_code=404, detail="Goal not found.")
    return {"goal": updated.to_dict()}


@router.delete("/{goal_id}")
def delete_goal(
    goal_id: str,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    if not GoalsEngine(db).delete_goal(goal_id, current_user.user_id):
        raise HTTPException(status_code=404, detail="Goal not found.")
    return {"status": "deleted"}
