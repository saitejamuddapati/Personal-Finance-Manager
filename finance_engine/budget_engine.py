"""
AI Personal Finance Manager - Budget Engine

Manages budgets, period-aware spending tracking, alerts, and recommendations.
"""

import uuid
from datetime import date, timedelta
from typing import List, Dict, Any, Optional

from database.db_manager import DatabaseManager, get_db_manager
from database.models import Budget
from utils.normalizer import DataNormalizer
from utils.logger import get_logger, get_audit_logger

logger = get_logger(__name__)


class BudgetEngine:
    """Manages budgets and spending tracking with strict user isolation."""

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        self.db = db_manager or get_db_manager()
        self.audit_logger = get_audit_logger()

    def create_budget(
        self,
        user_id: str,
        category: str,
        amount: float,
        period: str = "monthly",
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        alert_threshold: float = 0.8,
        currency: str = "INR",
        notes: Optional[str] = None,
    ) -> Optional[str]:
        if start_date is None:
            today = date.today()
            if period == "weekly":
                start_date = today - timedelta(days=today.weekday())
            elif period == "yearly":
                start_date = today.replace(month=1, day=1)
            else:
                start_date = today.replace(day=1)

        budget_id = str(uuid.uuid4())
        budget = Budget(
            budget_id=budget_id,
            user_id=user_id,
            category=category.strip(),
            amount=float(amount),
            currency=currency,
            period=period,
            start_date=start_date,
            end_date=end_date,
            alert_threshold=alert_threshold,
            notes=notes,
        )
        if self.db.insert_budget(budget):
            self.audit_logger.budget_created(budget_id, category, amount, user_id)
            return budget_id
        return None

    def get_budgets(self, user_id: str, active_only: bool = True) -> List[Budget]:
        return self.db.get_budgets(user_id, active_only)

    def update_budget(self, budget_id: str, user_id: str, **kwargs) -> bool:
        return self.db.update_budget(budget_id, user_id, **kwargs)

    def delete_budget(self, budget_id: str, user_id: str) -> bool:
        return self.db.delete_budget(budget_id, user_id)

    def get_budget_status(self, user_id: str) -> List[Dict[str, Any]]:
        """Compute tenant-isolated budget utilization across all user budgets."""
        budgets = self.get_budgets(user_id, active_only=True)
        if not budgets:
            return []

        results = []
        today = date.today()
        for b in budgets:
            # Compute active period window dynamically if end_date isn't pinned
            if b.period == "weekly":
                win_start = max(b.start_date, today - timedelta(days=today.weekday()))
                win_end = b.end_date or today
            elif b.period == "yearly":
                win_start = max(b.start_date, today.replace(month=1, day=1))
                win_end = b.end_date or today
            else:
                # Monthly: use current month if budget started earlier, or budget's start_date if latest month
                cur_month_start = today.replace(day=1)
                win_start = max(b.start_date, cur_month_start) if b.start_date <= cur_month_start else b.start_date
                win_end = b.end_date or today

            txs = self.db.get_transactions(
                user_id=user_id,
                start_date=win_start,
                end_date=win_end,
                category=b.category,
                transaction_type='debit',
                include_duplicates=False,
            )
            spent = sum(t.amount for t in txs)

            # Fallback to user's latest active month if current calendar month has 0 transactions yet
            if spent == 0:
                hist_txs = self.db.get_transactions(
                    user_id=user_id,
                    end_date=b.end_date,
                    category=b.category,
                    transaction_type='debit',
                    include_duplicates=False,
                )
                if hist_txs:
                    latest_d = max(t.date for t in hist_txs)
                    m_start = latest_d.replace(day=1)
                    spent = sum(t.amount for t in hist_txs if t.date >= m_start)

            utilization = (spent / b.amount * 100.0) if b.amount > 0 else 0.0
            if spent >= b.amount:
                status = "exceeded"
            elif spent >= b.amount * b.alert_threshold:
                status = "warning"
            else:
                status = "ok"

            results.append({
                'budget_id': b.budget_id,
                'user_id': b.user_id,
                'category': b.category,
                'budget_amount': round(b.amount, 2),
                'currency': b.currency,
                'period': b.period,
                'alert_threshold': b.alert_threshold,
                'spent_amount': round(spent, 2),
                'remaining_amount': round(max(0.0, b.amount - spent), 2),
                'utilization_pct': round(utilization, 1),
                'status': status,
                'notes': b.notes,
            })

        return results

    def check_budget_alerts(self, user_id: str) -> List[Dict[str, Any]]:
        budget_status = self.get_budget_status(user_id)
        alerts = []
        for budget in budget_status:
            sym = DataNormalizer.get_currency_symbol(budget.get('currency', 'INR'))
            if budget['status'] == 'exceeded':
                alerts.append({
                    'type': 'budget_exceeded',
                    'severity': 'high',
                    'category': budget['category'],
                    'budget_amount': budget['budget_amount'],
                    'spent_amount': budget['spent_amount'],
                    'utilization_pct': budget['utilization_pct'],
                    'message': f"Budget exceeded for {budget['category']}: Spent {sym}{budget['spent_amount']:,.2f} of {sym}{budget['budget_amount']:,.2f}",
                })
            elif budget['status'] == 'warning':
                alerts.append({
                    'type': 'budget_warning',
                    'severity': 'medium',
                    'category': budget['category'],
                    'budget_amount': budget['budget_amount'],
                    'spent_amount': budget['spent_amount'],
                    'utilization_pct': budget['utilization_pct'],
                    'message': f"Budget warning for {budget['category']}: {budget['utilization_pct']:.1f}% used",
                })
        return alerts

    def get_budget_recommendations(self, user_id: str) -> List[Dict[str, Any]]:
        from .analytics_engine import AnalyticsEngine
        analytics = AnalyticsEngine(self.db)

        end_date = date.today()
        start_date = end_date - timedelta(days=365)
        category_spending = analytics.get_category_breakdown(user_id, start_date, end_date)
        existing_budgets = self.get_budgets(user_id)
        budgeted_categories = {b.category.lower() for b in existing_budgets}

        # Determine how many distinct months of data user actually has
        monthly = self.db.get_monthly_spending(user_id, 12)
        num_months = max(1, len(monthly))

        recommendations = []
        for cat in category_spending:
            category_name = cat['category']
            avg_monthly = cat['total_amount'] / num_months
            if category_name.lower() not in budgeted_categories and category_name not in ('Income', 'Transfer'):
                recommended_amount = round(avg_monthly * 1.1, 2)
                recommendations.append({
                    'type': 'new_budget',
                    'category': category_name,
                    'recommended_amount': recommended_amount,
                    'based_on_avg_monthly': round(avg_monthly, 2),
                    'rationale': f"Based on average monthly spending of ₹{avg_monthly:,.2f}",
                })

        for budget in existing_budgets:
            matching = next((c for c in category_spending if c['category'].lower() == budget.category.lower()), None)
            if matching:
                avg_monthly = matching['total_amount'] / num_months
                utilization = avg_monthly / budget.amount if budget.amount > 0 else 0
                if utilization > 1.2:
                    recommendations.append({
                        'type': 'increase_budget',
                        'category': budget.category,
                        'current_amount': budget.amount,
                        'recommended_amount': round(avg_monthly * 1.1, 2),
                        'rationale': f"Consistently exceeding budget. Average monthly: ₹{avg_monthly:,.2f}",
                    })
                elif utilization < 0.5 and avg_monthly > 0:
                    recommendations.append({
                        'type': 'decrease_budget',
                        'category': budget.category,
                        'current_amount': budget.amount,
                        'recommended_amount': round(avg_monthly * 1.1, 2),
                        'rationale': f"Budget overallocated. Average monthly: ₹{avg_monthly:,.2f}",
                    })

        return recommendations

    def get_spending_forecast_vs_budget(self, user_id: str, days_ahead: int = 30) -> List[Dict[str, Any]]:
        budgets = self.get_budgets(user_id)
        budget_status = self.get_budget_status(user_id)
        forecasts = []
        for budget in budgets:
            status = next((s for s in budget_status if s['budget_id'] == budget.budget_id), None)
            if not status:
                continue
            spent = status['spent_amount']
            days_in_period = {'weekly': 7, 'yearly': 365}.get(budget.period, 30)
            days_elapsed = max(1, (date.today() - budget.start_date).days % days_in_period or 1)
            days_remaining = max(0, days_in_period - days_elapsed)
            daily_rate = spent / days_elapsed
            forecasted_spending = daily_rate * days_remaining
            projected_total = spent + forecasted_spending
            forecasts.append({
                'category': budget.category,
                'budget_amount': budget.amount,
                'spent_to_date': round(spent, 2),
                'remaining_budget': round(budget.amount - spent, 2),
                'days_remaining': days_remaining,
                'daily_spending_rate': round(daily_rate, 2),
                'forecasted_spending': round(forecasted_spending, 2),
                'projected_total': round(projected_total, 2),
                'on_track': projected_total <= budget.amount,
                'projected_overrun': round(max(0.0, projected_total - budget.amount), 2),
            })
        return forecasts
