"""
AI Personal Finance Manager - Workflow Planner

Plans multi-step analysis workflows based on user intent.
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field

from .intent_agent import IntentType, IntentAgent
from utils.logger import get_logger


logger = get_logger(__name__)


@dataclass
class WorkflowStep:
    """Single step in a workflow"""
    step_id: str
    action: str
    description: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    depends_on: List[str] = field(default_factory=list)
    output_key: Optional[str] = None


@dataclass
class Workflow:
    """Complete workflow definition"""
    workflow_id: str
    intent: str
    description: str
    steps: List[WorkflowStep]
    final_output_format: str = "natural_language"


class WorkflowPlanner:
    """Plans analysis workflows based on user intent"""
    
    def __init__(self, intent_agent: Optional[IntentAgent] = None):
        self.intent_agent = intent_agent or IntentAgent()
    
    def plan_workflow(
        self,
        query: str,
        user_id: str = "default_user"
    ) -> Workflow:
        """
        Plan workflow for user query
        
        Args:
            query: User's natural language query
            user_id: User identifier
            
        Returns:
            Planned workflow
        """
        # Classify intent
        intent_result = self.intent_agent.classify_intent(query)
        intent = intent_result['intent']
        entities = intent_result.get('extracted_entities', {})
        
        logger.info(f"Planning workflow for intent: {intent}")
        
        # Generate workflow based on intent
        workflow_generators = {
            IntentType.SPENDING_QUERY.value: self._spending_query_workflow,
            IntentType.INCOME_QUERY.value: self._income_query_workflow,
            IntentType.BUDGET_QUERY.value: self._budget_query_workflow,
            IntentType.CATEGORY_QUERY.value: self._category_query_workflow,
            IntentType.TREND_QUERY.value: self._trend_query_workflow,
            IntentType.COMPARISON_QUERY.value: self._comparison_query_workflow,
            IntentType.ANOMALY_QUERY.value: self._anomaly_query_workflow,
            IntentType.SUBSCRIPTION_QUERY.value: self._subscription_query_workflow,
            IntentType.SAVING_ADVICE.value: self._saving_advice_workflow,
            IntentType.FORECAST_QUERY.value: self._forecast_query_workflow,
            IntentType.GENERAL_ADVICE.value: self._general_advice_workflow,
            IntentType.GREETING.value: self._greeting_workflow,
        }
        
        generator = workflow_generators.get(intent, self._unknown_workflow)
        workflow = generator(query, user_id, entities)
        
        return workflow
    
    def _spending_query_workflow(
        self,
        query: str,
        user_id: str,
        entities: Dict[str, Any]
    ) -> Workflow:
        """Workflow for spending queries"""
        time_period = entities.get('time_period', 'this_month')
        category = entities.get('category')
        
        steps = [
            WorkflowStep(
                step_id="1",
                action="get_spending_summary",
                description=f"Get spending summary for {time_period}",
                parameters={
                    'user_id': user_id,
                    'time_period': time_period
                },
                output_key="spending_summary"
            )
        ]
        
        if category:
            steps.append(
                WorkflowStep(
                    step_id="2",
                    action="get_category_spending",
                    description=f"Get spending for category: {category}",
                    parameters={
                        'user_id': user_id,
                        'category': category,
                        'time_period': time_period
                    },
                    depends_on=["1"],
                    output_key="category_spending"
                )
            )
        
        return Workflow(
            workflow_id="spending_query",
            intent=IntentType.SPENDING_QUERY.value,
            description="Analyze spending for the requested period",
            steps=steps
        )
    
    def _income_query_workflow(
        self,
        query: str,
        user_id: str,
        entities: Dict[str, Any]
    ) -> Workflow:
        """Workflow for income queries"""
        time_period = entities.get('time_period', 'this_month')
        
        return Workflow(
            workflow_id="income_query",
            intent=IntentType.INCOME_QUERY.value,
            description="Analyze income for the requested period",
            steps=[
                WorkflowStep(
                    step_id="1",
                    action="get_income_analysis",
                    description=f"Get income analysis for {time_period}",
                    parameters={
                        'user_id': user_id,
                        'time_period': time_period
                    },
                    output_key="income_analysis"
                )
            ]
        )
    
    def _budget_query_workflow(
        self,
        query: str,
        user_id: str,
        entities: Dict[str, Any]
    ) -> Workflow:
        """Workflow for budget queries"""
        return Workflow(
            workflow_id="budget_query",
            intent=IntentType.BUDGET_QUERY.value,
            description="Get budget status and alerts",
            steps=[
                WorkflowStep(
                    step_id="1",
                    action="get_budget_status",
                    description="Get current budget status",
                    parameters={'user_id': user_id},
                    output_key="budget_status"
                ),
                WorkflowStep(
                    step_id="2",
                    action="check_budget_alerts",
                    description="Check for budget alerts",
                    parameters={'user_id': user_id},
                    depends_on=["1"],
                    output_key="budget_alerts"
                )
            ]
        )
    
    def _category_query_workflow(
        self,
        query: str,
        user_id: str,
        entities: Dict[str, Any]
    ) -> Workflow:
        """Workflow for category queries"""
        category = entities.get('category')
        
        return Workflow(
            workflow_id="category_query",
            intent=IntentType.CATEGORY_QUERY.value,
            description="Analyze spending by category",
            steps=[
                WorkflowStep(
                    step_id="1",
                    action="get_category_breakdown",
                    description="Get spending breakdown by category",
                    parameters={'user_id': user_id},
                    output_key="category_breakdown"
                ),
                WorkflowStep(
                    step_id="2",
                    action="get_category_spending",
                    description=f"Get detailed spending for category",
                    parameters={
                        'user_id': user_id,
                        'category': category
                    },
                    depends_on=["1"],
                    output_key="category_details"
                )
            ]
        )
    
    def _trend_query_workflow(
        self,
        query: str,
        user_id: str,
        entities: Dict[str, Any]
    ) -> Workflow:
        """Workflow for trend queries"""
        return Workflow(
            workflow_id="trend_query",
            intent=IntentType.TREND_QUERY.value,
            description="Analyze spending trends over time",
            steps=[
                WorkflowStep(
                    step_id="1",
                    action="get_monthly_trends",
                    description="Get monthly spending trends",
                    parameters={'user_id': user_id, 'months': 6},
                    output_key="monthly_trends"
                ),
                WorkflowStep(
                    step_id="2",
                    action="get_spending_trends",
                    description="Analyze spending trend direction",
                    parameters={'user_id': user_id},
                    depends_on=["1"],
                    output_key="trend_analysis"
                )
            ]
        )
    
    def _comparison_query_workflow(
        self,
        query: str,
        user_id: str,
        entities: Dict[str, Any]
    ) -> Workflow:
        """Workflow for comparison queries"""
        return Workflow(
            workflow_id="comparison_query",
            intent=IntentType.COMPARISON_QUERY.value,
            description="Compare spending between periods",
            steps=[
                WorkflowStep(
                    step_id="1",
                    action="compare_periods",
                    description="Compare current vs previous period",
                    parameters={'user_id': user_id},
                    output_key="period_comparison"
                )
            ]
        )
    
    def _anomaly_query_workflow(
        self,
        query: str,
        user_id: str,
        entities: Dict[str, Any]
    ) -> Workflow:
        """Workflow for anomaly queries"""
        return Workflow(
            workflow_id="anomaly_query",
            intent=IntentType.ANOMALY_QUERY.value,
            description="Detect and report anomalies",
            steps=[
                WorkflowStep(
                    step_id="1",
                    action="detect_anomalies",
                    description="Detect anomalous transactions",
                    parameters={'user_id': user_id},
                    output_key="anomalies"
                ),
                WorkflowStep(
                    step_id="2",
                    action="get_anomaly_summary",
                    description="Get anomaly summary",
                    parameters={'user_id': user_id},
                    depends_on=["1"],
                    output_key="anomaly_summary"
                )
            ]
        )
    
    def _subscription_query_workflow(
        self,
        query: str,
        user_id: str,
        entities: Dict[str, Any]
    ) -> Workflow:
        """Workflow for subscription queries"""
        return Workflow(
            workflow_id="subscription_query",
            intent=IntentType.SUBSCRIPTION_QUERY.value,
            description="Analyze subscriptions and recurring payments",
            steps=[
                WorkflowStep(
                    step_id="1",
                    action="get_subscription_summary",
                    description="Get subscription summary",
                    parameters={'user_id': user_id},
                    output_key="subscription_summary"
                ),
                WorkflowStep(
                    step_id="2",
                    action="get_upcoming_charges",
                    description="Get upcoming subscription charges",
                    parameters={'user_id': user_id, 'days': 30},
                    depends_on=["1"],
                    output_key="upcoming_charges"
                )
            ]
        )
    
    def _saving_advice_workflow(
        self,
        query: str,
        user_id: str,
        entities: Dict[str, Any]
    ) -> Workflow:
        """Workflow for saving advice queries"""
        return Workflow(
            workflow_id="saving_advice",
            intent=IntentType.SAVING_ADVICE.value,
            description="Generate personalized saving advice",
            steps=[
                WorkflowStep(
                    step_id="1",
                    action="get_spending_summary",
                    description="Get spending summary",
                    parameters={'user_id': user_id},
                    output_key="spending_summary"
                ),
                WorkflowStep(
                    step_id="2",
                    action="get_category_breakdown",
                    description="Get category breakdown",
                    parameters={'user_id': user_id},
                    depends_on=["1"],
                    output_key="category_breakdown"
                ),
                WorkflowStep(
                    step_id="3",
                    action="get_budget_recommendations",
                    description="Get budget recommendations",
                    parameters={'user_id': user_id},
                    depends_on=["2"],
                    output_key="recommendations"
                ),
                WorkflowStep(
                    step_id="4",
                    action="generate_saving_insights",
                    description="Generate saving insights",
                    parameters={'user_id': user_id},
                    depends_on=["1", "2", "3"],
                    output_key="saving_insights"
                )
            ]
        )
    
    def _forecast_query_workflow(
        self,
        query: str,
        user_id: str,
        entities: Dict[str, Any]
    ) -> Workflow:
        """Workflow for forecast queries"""
        return Workflow(
            workflow_id="forecast_query",
            intent=IntentType.FORECAST_QUERY.value,
            description="Forecast future spending",
            steps=[
                WorkflowStep(
                    step_id="1",
                    action="get_spending_forecast",
                    description="Get spending forecast",
                    parameters={'user_id': user_id, 'days': 30},
                    output_key="forecast"
                ),
                WorkflowStep(
                    step_id="2",
                    action="get_monthly_forecast",
                    description="Get monthly forecast summary",
                    parameters={'user_id': user_id, 'months': 3},
                    depends_on=["1"],
                    output_key="monthly_forecast"
                )
            ]
        )
    
    def _general_advice_workflow(
        self,
        query: str,
        user_id: str,
        entities: Dict[str, Any]
    ) -> Workflow:
        """Workflow for general advice queries"""
        return Workflow(
            workflow_id="general_advice",
            intent=IntentType.GENERAL_ADVICE.value,
            description="Provide general financial advice",
            steps=[
                WorkflowStep(
                    step_id="1",
                    action="get_financial_health_score",
                    description="Get financial health score",
                    parameters={'user_id': user_id},
                    output_key="health_score"
                ),
                WorkflowStep(
                    step_id="2",
                    action="get_financial_summary",
                    description="Get financial summary",
                    parameters={'user_id': user_id},
                    depends_on=["1"],
                    output_key="financial_summary"
                )
            ]
        )
    
    def _greeting_workflow(
        self,
        query: str,
        user_id: str,
        entities: Dict[str, Any]
    ) -> Workflow:
        """Workflow for greetings"""
        return Workflow(
            workflow_id="greeting",
            intent=IntentType.GREETING.value,
            description="Respond to greeting",
            steps=[
                WorkflowStep(
                    step_id="1",
                    action="generate_greeting",
                    description="Generate greeting response",
                    parameters={'user_id': user_id},
                    output_key="greeting"
                )
            ]
        )
    
    def _unknown_workflow(
        self,
        query: str,
        user_id: str,
        entities: Dict[str, Any]
    ) -> Workflow:
        """Fallback workflow for unknown intents"""
        return Workflow(
            workflow_id="unknown",
            intent=IntentType.UNKNOWN.value,
            description="Handle unknown query",
            steps=[
                WorkflowStep(
                    step_id="1",
                    action="generate_clarification",
                    description="Ask for clarification",
                    parameters={'query': query},
                    output_key="clarification"
                )
            ]
        )


# Global planner instance
_workflow_planner: Optional[WorkflowPlanner] = None


def get_workflow_planner(intent_agent: Optional[IntentAgent] = None) -> WorkflowPlanner:
    """Get or create global workflow planner"""
    global _workflow_planner
    if _workflow_planner is None:
        _workflow_planner = WorkflowPlanner(intent_agent)
    return _workflow_planner
