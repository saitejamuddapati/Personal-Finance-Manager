"""
AI Personal Finance Manager - Analysis Agent
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, date, timedelta

from .workflow_planner import Workflow, WorkflowStep
from database.db_manager import DatabaseManager, get_db_manager
from finance_engine.analytics_engine import AnalyticsEngine
from finance_engine.budget_engine import BudgetEngine
from finance_engine.anomaly_detector import AnomalyDetector
from finance_engine.subscription_detector import SubscriptionDetector
from finance_engine.health_score_engine import HealthScoreEngine
from ml_models.forecasting import ForecastingModel
from utils.logger import get_logger

logger = get_logger(__name__)


class AnalysisAgent:
    """Executes financial analysis workflows strictly scoped to the authenticated user."""

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        self.db = db_manager or get_db_manager()
        self.analytics = AnalyticsEngine(self.db)
        self.budget = BudgetEngine(self.db)
        self.anomaly = AnomalyDetector(self.db)
        self.subscription = SubscriptionDetector(self.db)
        self.health = HealthScoreEngine(self.db)

    def execute_workflow(self, workflow: Workflow, user_id: str) -> Dict[str, Any]:
        results: Dict[str, Any] = {}
        executed_steps = set()

        for step in workflow.steps:
            if step.depends_on and not all(dep in executed_steps for dep in step.depends_on):
                continue
            try:
                result = self._execute_step(step, user_id, results)
                if step.output_key:
                    results[step.output_key] = result
                executed_steps.add(step.step_id)
            except Exception as e:
                logger.error(f"Error executing step {step.step_id}: {e}")
                results[f"{step.output_key}_error"] = str(e)

        return {
            'workflow_id': workflow.workflow_id,
            'intent': workflow.intent,
            'results': results,
            'steps_executed': len(executed_steps),
            'total_steps': len(workflow.steps),
        }

    def _execute_step(self, step: WorkflowStep, user_id: str, previous_results: Dict[str, Any]) -> Any:
        params = step.parameters.copy()
        params['user_id'] = user_id
        for key, value in params.items():
            if isinstance(value, str) and value.startswith('$'):
                ref = value[1:]
                if ref in previous_results:
                    params[key] = previous_results[ref]

        action_methods = {
            'get_spending_summary': self._get_spending_summary,
            'get_income_analysis': self._get_income_analysis,
            'get_budget_status': self._get_budget_status,
            'check_budget_alerts': self._check_budget_alerts,
            'get_category_breakdown': self._get_category_breakdown,
            'get_category_spending': self._get_category_spending,
            'get_monthly_trends': self._get_monthly_trends,
            'get_spending_trends': self._get_spending_trends,
            'compare_periods': self._compare_periods,
            'detect_anomalies': self._detect_anomalies,
            'get_anomaly_summary': self._get_anomaly_summary,
            'get_subscription_summary': self._get_subscription_summary,
            'get_upcoming_charges': self._get_upcoming_charges,
            'get_budget_recommendations': self._get_budget_recommendations,
            'get_spending_forecast': self._get_spending_forecast,
            'get_monthly_forecast': self._get_monthly_forecast,
            'get_financial_health_score': self._get_financial_health_score,
            'get_financial_summary': self._get_financial_summary,
            'generate_greeting': self._generate_greeting,
            'generate_clarification': self._generate_clarification,
        }
        method = action_methods.get(step.action)
        return method(**params) if method else None

    def _get_spending_summary(self, user_id: str, time_period: str = 'all', **kwargs) -> Dict[str, Any]:
        start_date, end_date = self._parse_time_period(time_period)
        summary = self.analytics.get_spending_summary(user_id, start_date, end_date)
        if summary['transaction_count'] == 0 and start_date is not None:
            summary = self.analytics.get_spending_summary(user_id)
            summary['note'] = 'Showing all available ledger history'
        return summary

    def _get_income_analysis(self, user_id: str, time_period: str = 'this_year', **kwargs) -> Dict[str, Any]:
        months = 6 if time_period == 'last_6_months' else 12
        return self.analytics.get_income_analysis(user_id, months)

    def _get_budget_status(self, user_id: str, **kwargs) -> List[Dict[str, Any]]:
        return self.budget.get_budget_status(user_id)

    def _check_budget_alerts(self, user_id: str, **kwargs) -> List[Dict[str, Any]]:
        return self.budget.check_budget_alerts(user_id)

    def _get_category_breakdown(self, user_id: str, time_period: str = 'all', **kwargs) -> List[Dict[str, Any]]:
        start_date, end_date = self._parse_time_period(time_period)
        cats = self.analytics.get_category_breakdown(user_id, start_date, end_date)
        if not cats and start_date is not None:
            cats = self.analytics.get_category_breakdown(user_id)
        return cats

    def _get_category_spending(
        self, user_id: str, category: Optional[str] = None, time_period: str = 'all', **kwargs
    ) -> Dict[str, Any]:
        if not category:
            return {'error': 'No category specified'}
        start_date, end_date = self._parse_time_period(time_period)
        transactions = self.db.get_transactions(
            user_id=user_id,
            start_date=start_date,
            end_date=end_date,
            category=category,
            transaction_type='debit',
            include_duplicates=False,
        )
        if not transactions and start_date is not None:
            transactions = self.db.get_transactions(
                user_id=user_id, category=category, transaction_type='debit', include_duplicates=False
            )
        total = sum(t.amount for t in transactions)
        return {
            'category': category,
            'total_spent': round(total, 2),
            'transaction_count': len(transactions),
            'average_amount': round(total / len(transactions), 2) if transactions else 0.0,
        }

    def _get_monthly_trends(self, user_id: str, months: int = 6, **kwargs) -> List[Dict[str, Any]]:
        return self.analytics.get_monthly_trends(user_id, months)

    def _get_spending_trends(self, user_id: str, **kwargs) -> Dict[str, Any]:
        return self.analytics.get_spending_trends(user_id)

    def _compare_periods(self, user_id: str, **kwargs) -> Dict[str, Any]:
        return self.analytics.compare_periods(user_id)

    def _detect_anomalies(self, user_id: str, **kwargs) -> Dict[str, Any]:
        return self.anomaly.detect_all_anomalies(user_id)

    def _get_anomaly_summary(self, user_id: str, **kwargs) -> Dict[str, Any]:
        return self.anomaly.get_anomaly_summary(user_id)

    def _get_subscription_summary(self, user_id: str, **kwargs) -> Dict[str, Any]:
        return self.subscription.get_subscription_summary(user_id)

    def _get_upcoming_charges(self, user_id: str, days: int = 30, **kwargs) -> List[Dict[str, Any]]:
        return self.subscription.get_upcoming_charges(user_id, days)

    def _get_budget_recommendations(self, user_id: str, **kwargs) -> List[Dict[str, Any]]:
        return self.budget.get_budget_recommendations(user_id)

    def _get_spending_forecast(self, user_id: str, days: int = 30, **kwargs) -> Dict[str, Any]:
        transactions = self.db.get_transactions(user_id=user_id, include_duplicates=False)
        tx_dicts = [t.to_dict() for t in transactions]
        model = ForecastingModel(periods=days)
        model.fit(tx_dicts)
        return model.get_forecast_summary(days)

    def _get_monthly_forecast(self, user_id: str, months: int = 3, **kwargs) -> List[Dict[str, Any]]:
        transactions = self.db.get_transactions(user_id=user_id, include_duplicates=False)
        tx_dicts = [t.to_dict() for t in transactions]
        model = ForecastingModel()
        model.fit(tx_dicts)
        return model.get_monthly_forecast(months)

    def _get_financial_health_score(self, user_id: str, **kwargs) -> Dict[str, Any]:
        return self.health.calculate_health_score(user_id)

    def _get_financial_summary(self, user_id: str, **kwargs) -> Dict[str, Any]:
        return self.health.get_financial_summary(user_id)

    def _generate_greeting(self, user_id: str, **kwargs) -> str:
        hour = datetime.now().hour
        if 5 <= hour < 12:
            g = "Good morning"
        elif 12 <= hour < 17:
            g = "Good afternoon"
        else:
            g = "Good evening"
        return f"{g}! I'm your AI Financial Advisor. Ask me about your spending, budgets, UPI patterns, anomalies, or savings goals."

    def _generate_clarification(self, query: str = "", **kwargs) -> str:
        return (
            "I can analyze your ledger in real time. Try asking:\n"
            "- What is my biggest spending category?\n"
            "- Are there any unusual or anomalous transactions?\n"
            "- How can I improve my savings rate?\n"
            "- Show my active subscriptions and upcoming charges."
        )

    def _parse_time_period(self, time_period: str) -> tuple:
        today = date.today()
        if time_period == 'today':
            return today, today
        elif time_period == 'yesterday':
            y = today - timedelta(days=1)
            return y, y
        elif time_period == 'this_week':
            return today - timedelta(days=today.weekday()), today
        elif time_period == 'this_month':
            return today.replace(day=1), today
        elif time_period == 'last_month':
            end = today.replace(day=1) - timedelta(days=1)
            return end.replace(day=1), end
        elif time_period == 'this_year':
            return today.replace(month=1, day=1), today
        elif time_period == 'last_3_months':
            return today - timedelta(days=90), today
        elif time_period == 'last_6_months':
            return today - timedelta(days=180), today
        elif time_period == 'last_year':
            return today - timedelta(days=365), today
        return None, None


_analysis_agent: Optional[AnalysisAgent] = None


def get_analysis_agent(db_manager: Optional[DatabaseManager] = None) -> AnalysisAgent:
    global _analysis_agent
    if _analysis_agent is None:
        _analysis_agent = AnalysisAgent(db_manager)
    return _analysis_agent
