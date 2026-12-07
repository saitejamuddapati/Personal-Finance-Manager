"""
AI Personal Finance Manager - Health Score Engine
"""

import numpy as np
from datetime import datetime, date, timedelta
from typing import Dict, Any, Optional, List

from database.db_manager import DatabaseManager, get_db_manager
from utils.logger import get_logger

logger = get_logger(__name__)


class HealthScoreEngine:
    """Calculates comprehensive financial health scores strictly scoped to a user."""

    DEFAULT_WEIGHTS = {
        'savings_rate': 0.25,
        'spending_volatility': 0.20,
        'debt_ratio': 0.20,
        'budget_adherence': 0.20,
        'emergency_fund_coverage': 0.15,
    }

    def __init__(self, db_manager: Optional[DatabaseManager] = None, weights: Optional[Dict[str, float]] = None):
        self.db = db_manager or get_db_manager()
        self.weights = weights or self.DEFAULT_WEIGHTS

    def calculate_health_score(self, user_id: str, months: int = 12) -> Dict[str, Any]:
        end_date = date.today()
        start_date = end_date - timedelta(days=30 * months)

        # Fallback to all-time if recent window has no transactions
        totals = self.db.get_total_spending(user_id, start_date, end_date)
        if totals['transaction_count'] == 0:
            start_date = None
            end_date = None

        savings_score = self._calculate_savings_rate_score(user_id, start_date, end_date)
        volatility_score = self._calculate_volatility_score(user_id)
        debt_score = self._calculate_debt_ratio_score(user_id)
        budget_score = self._calculate_budget_adherence_score(user_id)
        emergency_score = self._calculate_emergency_fund_score(user_id)

        component_scores = {
            'savings_rate': savings_score,
            'spending_volatility': volatility_score,
            'debt_ratio': debt_score,
            'budget_adherence': budget_score,
            'emergency_fund_coverage': emergency_score,
        }

        overall_score = sum(component_scores[k] * self.weights[k] for k in component_scores)
        grade = self._score_to_grade(overall_score)
        recommendations = self._generate_recommendations(component_scores)

        return {
            'overall_score': round(float(overall_score), 1),
            'grade': grade,
            'component_scores': {k: round(float(v), 1) for k, v in component_scores.items()},
            'recommendations': recommendations,
            'analysis_period_months': months,
            'calculated_at': datetime.utcnow().isoformat(),
        }

    def _calculate_savings_rate_score(self, user_id: str, start_date: Optional[date], end_date: Optional[date]) -> float:
        totals = self.db.get_total_spending(user_id, start_date, end_date)
        income = totals['total_income']
        spending = totals['total_spending']
        if income <= 0:
            return 0.0
        savings_rate = (income - spending) / income
        if savings_rate >= 0.20:
            return 100.0
        elif savings_rate >= 0.15:
            return 85.0 + (savings_rate - 0.15) / 0.05 * 15.0
        elif savings_rate >= 0.10:
            return 70.0 + (savings_rate - 0.10) / 0.05 * 15.0
        elif savings_rate >= 0.05:
            return 50.0 + (savings_rate - 0.05) / 0.05 * 20.0
        elif savings_rate >= 0:
            return 25.0 + savings_rate / 0.05 * 25.0
        return max(0.0, 25.0 + savings_rate * 100.0)

    def _calculate_volatility_score(self, user_id: str) -> float:
        monthly = self.db.get_monthly_spending(user_id, 12)
        if len(monthly) < 2:
            return 60.0
        spending_values = [float(m['total_spending']) for m in monthly]
        mean_spending = float(np.mean(spending_values))
        if mean_spending == 0:
            return 60.0
        cv = float(np.std(spending_values)) / mean_spending
        if cv < 0.1:
            return 100.0
        elif cv < 0.2:
            return 80.0 + (0.2 - cv) / 0.1 * 20.0
        elif cv < 0.3:
            return 60.0 + (0.3 - cv) / 0.1 * 20.0
        elif cv < 0.5:
            return 40.0 + (0.5 - cv) / 0.2 * 20.0
        return max(20.0, 40.0 - (cv - 0.5) * 40.0)

    def _calculate_debt_ratio_score(self, user_id: str) -> float:
        transactions = self.db.get_transactions(user_id=user_id, transaction_type='debit', include_duplicates=False)
        debt_keywords = ['loan', 'emi', 'credit card', 'debt', 'interest', 'finance charge']
        debt_payments = sum(
            t.amount for t in transactions
            if any(kw in (t.description or '').lower() for kw in debt_keywords)
        )
        total_spending = sum(t.amount for t in transactions)
        if total_spending == 0:
            return 100.0
        debt_ratio = debt_payments / total_spending
        if debt_ratio < 0.05:
            return 100.0
        elif debt_ratio < 0.10:
            return 80.0 + (0.10 - debt_ratio) / 0.05 * 20.0
        elif debt_ratio < 0.20:
            return 60.0 + (0.20 - debt_ratio) / 0.10 * 20.0
        elif debt_ratio < 0.30:
            return 40.0 + (0.30 - debt_ratio) / 0.10 * 20.0
        return max(20.0, 40.0 - (debt_ratio - 0.30) * 100.0)

    def _calculate_budget_adherence_score(self, user_id: str) -> float:
        from .budget_engine import BudgetEngine
        budget_status = BudgetEngine(self.db).get_budget_status(user_id)
        if not budget_status:
            return 75.0
        adherence_scores = []
        for budget in budget_status:
            utilization = budget['utilization_pct'] / 100.0
            if utilization < 0.8:
                score = 100.0
            elif utilization < 1.0:
                score = 80.0 + (1.0 - utilization) / 0.2 * 20.0
            elif utilization < 1.1:
                score = 60.0 + (1.1 - utilization) / 0.1 * 20.0
            elif utilization < 1.2:
                score = 40.0 + (1.2 - utilization) / 0.1 * 20.0
            else:
                score = max(20.0, 40.0 - (utilization - 1.2) * 100.0)
            adherence_scores.append(score)
        return float(np.mean(adherence_scores)) if adherence_scores else 75.0

    def _calculate_emergency_fund_score(self, user_id: str) -> float:
        monthly = self.db.get_monthly_spending(user_id, 6)
        if not monthly:
            return 50.0
        avg_monthly_spending = float(np.mean([m['total_spending'] for m in monthly]))

        # Include liquid balances from linked accounts (bank/upi/wallet/cash) + net positive cashflow
        accounts = self.db.get_linked_accounts(user_id)
        liquid_balance = sum(
            a.balance for a in accounts if a.account_type in ('bank', 'upi', 'wallet', 'cash') and a.is_active
        )
        totals = self.db.get_total_spending(user_id)
        assumed_savings = max(0.0, totals['total_income'] - totals['total_spending'])
        total_reserve = liquid_balance + assumed_savings

        if avg_monthly_spending == 0:
            return 100.0 if total_reserve > 0 else 50.0
        months_covered = total_reserve / avg_monthly_spending
        if months_covered >= 6:
            return 100.0
        elif months_covered >= 3:
            return 75.0 + (months_covered - 3) / 3 * 25.0
        elif months_covered >= 1:
            return 50.0 + (months_covered - 1) / 2 * 25.0
        return max(0.0, months_covered * 50.0)

    def _score_to_grade(self, score: float) -> str:
        if score >= 90:
            return 'A'
        elif score >= 80:
            return 'B'
        elif score >= 70:
            return 'C'
        elif score >= 60:
            return 'D'
        return 'F'

    def _generate_recommendations(self, component_scores: Dict[str, float]) -> List[Dict[str, Any]]:
        recommendations = []
        if component_scores['savings_rate'] < 50:
            recommendations.append({
                'priority': 'high',
                'category': 'savings',
                'title': 'Increase Your Savings Rate',
                'description': 'Your savings rate is below recommended levels. Aim to save at least 15-20% of monthly income.',
                'action_steps': ['Automate payday transfers to savings', 'Audit discretionary UPI spends'],
            })
        elif component_scores['savings_rate'] < 75:
            recommendations.append({
                'priority': 'medium',
                'category': 'savings',
                'title': 'Step Up Monthly Savings',
                'description': 'Solid foundation! Increasing automated savings by 3-5% accelerates goal completion.',
                'action_steps': ['Enable auto-sweep to high-yield savings or SIPs', 'Trim underused subscriptions'],
            })

        if component_scores['spending_volatility'] < 60:
            recommendations.append({
                'priority': 'medium',
                'category': 'spending',
                'title': 'Smooth Out Spending Spikes',
                'description': 'Large month-to-month swings reduce cashflow predictability.',
                'action_steps': ['Set sinking funds for irregular large purchases', 'Track weekly category caps'],
            })

        if component_scores['budget_adherence'] < 65:
            recommendations.append({
                'priority': 'high',
                'category': 'budgeting',
                'title': 'Calibrate Category Budgets',
                'description': 'Active budgets are crossing thresholds. Rebalance limits or tighten alerts.',
                'action_steps': ['Review exceeded budget categories', 'Enable 80% early warning threshold'],
            })

        if component_scores['emergency_fund_coverage'] < 60:
            recommendations.append({
                'priority': 'high',
                'category': 'emergency_fund',
                'title': 'Strengthen Emergency Reserve',
                'description': 'Target 3-6 months of core monthly expenses in liquid accounts.',
                'action_steps': ['Build a ₹50,000 starter buffer first', 'Park reserve in liquid funds/high-yield account'],
            })

        priority_order = {'high': 0, 'medium': 1, 'low': 2}
        recommendations.sort(key=lambda x: priority_order.get(x['priority'], 3))
        return recommendations

    def get_financial_summary(self, user_id: str) -> Dict[str, Any]:
        health = self.calculate_health_score(user_id)
        from .analytics_engine import AnalyticsEngine
        summary = AnalyticsEngine(self.db).get_spending_summary(user_id)
        monthly = self.db.get_monthly_spending(user_id, 6)
        return {
            'health_score': health,
            'current_month': {
                'spending': monthly[0]['total_spending'] if monthly else 0.0,
                'income': monthly[0]['total_income'] if monthly else 0.0,
            },
            'average_monthly': {
                'spending': round(float(np.mean([m['total_spending'] for m in monthly])), 2) if monthly else 0.0,
                'income': round(float(np.mean([m['total_income'] for m in monthly])), 2) if monthly else 0.0,
            },
            'ytd_summary': summary,
        }
