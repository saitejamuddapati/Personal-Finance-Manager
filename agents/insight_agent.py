"""
AI Personal Finance Manager - Insight Agent
"""

from typing import Dict, Any, List, Optional

from .llm_client import LLMClient, get_llm_client
from finance_engine.analytics_engine import AnalyticsEngine
from finance_engine.budget_engine import BudgetEngine
from finance_engine.health_score_engine import HealthScoreEngine
from finance_engine.subscription_detector import SubscriptionDetector
from database.db_manager import DatabaseManager, get_db_manager
from utils.logger import get_logger

logger = get_logger(__name__)


class InsightAgent:
    """Generates rule-grounded + Groq-powered personalized financial insights."""

    def __init__(self, llm_client: Optional[LLMClient] = None, db_manager: Optional[DatabaseManager] = None):
        self.llm = llm_client or get_llm_client()
        self.db = db_manager or get_db_manager()
        self.analytics = AnalyticsEngine(self.db)
        self.budget = BudgetEngine(self.db)
        self.health = HealthScoreEngine(self.db)

    def generate_insights(
        self,
        user_id: str,
        insight_types: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        if insight_types is None:
            insight_types = ['spending', 'saving', 'budget', 'trend']

        insights: List[Dict[str, Any]] = []
        if 'spending' in insight_types:
            insights.extend(self._generate_spending_insights(user_id))
        if 'saving' in insight_types:
            insights.extend(self._generate_saving_insights(user_id))
        if 'budget' in insight_types:
            insights.extend(self._generate_budget_insights(user_id))
        if 'trend' in insight_types:
            insights.extend(self._generate_trend_insights(user_id))

        priority_order = {'high': 0, 'medium': 1, 'low': 2}
        insights.sort(key=lambda x: priority_order.get(x.get('priority', 'low'), 3))
        return insights[:6]

    def _generate_spending_insights(self, user_id: str) -> List[Dict[str, Any]]:
        insights = []
        categories = self.analytics.get_category_breakdown(user_id)
        if not categories:
            return insights

        top_category = categories[0]
        if top_category['percentage'] > 30:
            insights.append({
                'type': 'spending_concentration',
                'priority': 'medium',
                'title': f"High concentration in {top_category['category']}",
                'description': (
                    f"{top_category['percentage']:.1f}% of your spending goes to {top_category['category']} "
                    f"(₹{top_category['total_amount']:,.2f})."
                ),
                'action': f"Review {top_category['category']} charges to uncover 10% optimization opportunities.",
                'potential_savings': round(top_category['total_amount'] * 0.1, 2),
            })

        trends = self.analytics.get_spending_trends(user_id)
        if trends.get('trend') == 'increasing':
            insights.append({
                'type': 'spending_increase',
                'priority': 'high',
                'title': 'Monthly Spending Is Trending Upward',
                'description': f"Spending rose {trends.get('month_over_month_change', 0):.1f}% vs the prior month.",
                'action': 'Audit discretionary UPI and retail transactions to stabilize outflow.',
                'potential_savings': round(trends.get('monthly_average', 0) * 0.15, 2),
            })
        return insights

    def _generate_saving_insights(self, user_id: str) -> List[Dict[str, Any]]:
        insights = []
        health = self.health.calculate_health_score(user_id)
        savings_score = health['component_scores'].get('savings_rate', 50)
        summary = self.analytics.get_spending_summary(user_id)
        income = summary.get('total_income', 0)
        spending = summary.get('total_spending', 0)

        if income > 0 and savings_score < 60:
            current_rate = (income - spending) / income * 100
            insights.append({
                'type': 'low_savings',
                'priority': 'high',
                'title': 'Savings Rate Below Target',
                'description': f"Current savings rate is {current_rate:.1f}%. Target 20%+ for strong financial resilience.",
                'action': 'Set up an automated SIP or high-yield savings transfer on payday.',
                'potential_savings': round(max(0.0, income * 0.1), 2),
            })

        sub_analysis = SubscriptionDetector(self.db).analyze_subscription_spending(user_id)
        monthly_subs = sub_analysis.get('total_monthly', 0)
        if monthly_subs > 500:
            insights.append({
                'type': 'subscription_audit',
                'priority': 'medium',
                'title': f"₹{monthly_subs:,.2f}/mo in Recurring Subscriptions",
                'description': f"Annualized recurring commitment of ₹{monthly_subs * 12:,.2f}.",
                'action': 'Cancel unused OTT, SaaS, or membership renewals.',
                'potential_savings': round(monthly_subs * 0.25, 2),
            })
        return insights

    def _generate_budget_insights(self, user_id: str) -> List[Dict[str, Any]]:
        insights = []
        alerts = self.budget.check_budget_alerts(user_id)
        for alert in alerts:
            if alert['severity'] == 'high':
                insights.append({
                    'type': 'budget_exceeded',
                    'priority': 'high',
                    'title': f"Budget Exceeded: {alert['category']}",
                    'description': alert['message'],
                    'action': 'Freeze non-essential purchases in this category until next cycle.',
                    'potential_savings': round(max(0.0, alert['spent_amount'] - alert['budget_amount']), 2),
                })
        recommendations = self.budget.get_budget_recommendations(user_id)
        for rec in recommendations[:2]:
            if rec['type'] == 'new_budget':
                insights.append({
                    'type': 'budget_recommendation',
                    'priority': 'low',
                    'title': f"Create Budget for {rec['category']}",
                    'description': f"Average monthly spend is ₹{rec['based_on_avg_monthly']:,.2f}.",
                    'action': f"Set a monthly cap of ₹{rec['recommended_amount']:,.2f}.",
                    'potential_savings': round(rec['based_on_avg_monthly'] * 0.1, 2),
                })
        return insights

    def _generate_trend_insights(self, user_id: str) -> List[Dict[str, Any]]:
        insights = []
        comparison = self.analytics.compare_periods(user_id)
        spending_change = comparison.get('spending_change_pct', 0)
        if spending_change > 20:
            insights.append({
                'type': 'spending_surge',
                'priority': 'high',
                'title': 'Period-over-Period Spending Surge',
                'description': f"Spending is up {spending_change:.1f}% vs the prior period.",
                'action': 'Inspect top expenses and recent UPI outflows.',
                'potential_savings': round(comparison['current_period']['spending'] * 0.1, 2),
            })
        elif spending_change < -10:
            insights.append({
                'type': 'spending_decrease',
                'priority': 'low',
                'title': 'Spending Efficiency Improved',
                'description': f"Spending dropped {abs(spending_change):.1f}% compared to last period.",
                'action': 'Allocate surplus savings directly into your primary goal.',
                'potential_savings': 0.0,
            })
        return insights


def get_insight_agent(
    llm_client: Optional[LLMClient] = None,
    db_manager: Optional[DatabaseManager] = None,
) -> InsightAgent:
    return InsightAgent(llm_client, db_manager)
