"""
AI Personal Finance Manager - Goals Engine
"""

import math
import uuid
from datetime import date, timedelta
from typing import List, Dict, Any, Optional

from database.db_manager import DatabaseManager, get_db_manager
from database.models import SavingsGoal


class GoalsEngine:
    """Manages savings goals and completion projections."""

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        self.db = db_manager or get_db_manager()

    def create_goal(
        self,
        user_id: str,
        name: str,
        target_amount: float,
        current_amount: float = 0.0,
        monthly_contribution: float = 0.0,
        category: str = "Savings",
        currency: str = "INR",
        target_date: Optional[date] = None,
        priority: str = "medium",
    ) -> SavingsGoal:
        goal = SavingsGoal(
            goal_id=str(uuid.uuid4()),
            user_id=user_id,
            name=name.strip(),
            target_amount=float(target_amount),
            current_amount=float(current_amount),
            monthly_contribution=float(monthly_contribution),
            category=category,
            currency=currency,
            target_date=target_date,
            priority=priority,
            status="completed" if current_amount >= target_amount else "active",
        )
        self.db.insert_goal(goal)
        return goal

    def list_goals(self, user_id: str) -> List[Dict[str, Any]]:
        goals = self.db.get_goals(user_id)
        enriched = []
        for g in goals:
            d = g.to_dict()
            remaining = max(0.0, g.target_amount - g.current_amount)
            d['remaining_amount'] = round(remaining, 2)
            if remaining == 0:
                d['projected_months'] = 0
                d['projected_completion_date'] = date.today().isoformat()
            elif g.monthly_contribution > 0:
                months_needed = math.ceil(remaining / g.monthly_contribution)
                d['projected_months'] = months_needed
                d['projected_completion_date'] = (date.today() + timedelta(days=30 * months_needed)).isoformat()
            else:
                d['projected_months'] = None
                d['projected_completion_date'] = None
            enriched.append(d)
        return enriched

    def contribute(self, goal_id: str, user_id: str, amount: float) -> Optional[SavingsGoal]:
        goals = [g for g in self.db.get_goals(user_id) if g.goal_id == goal_id]
        if not goals:
            return None
        g = goals[0]
        new_amt = max(0.0, g.current_amount + float(amount))
        new_status = "completed" if new_amt >= g.target_amount else "active"
        return self.db.update_goal(goal_id, user_id, current_amount=new_amt, status=new_status)

    def update_goal(self, goal_id: str, user_id: str, **fields) -> Optional[SavingsGoal]:
        return self.db.update_goal(goal_id, user_id, **fields)

    def delete_goal(self, goal_id: str, user_id: str) -> bool:
        return self.db.delete_goal(goal_id, user_id)
