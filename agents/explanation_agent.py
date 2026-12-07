"""
AI Personal Finance Manager - Explanation Agent

Explains financial concepts and recommendations.
"""

from typing import Dict, Any, Optional

from .llm_client import LLMClient, get_llm_client
from utils.logger import get_logger


logger = get_logger(__name__)


class ExplanationAgent:
    """Explains financial concepts and system recommendations"""
    
    # Financial concept explanations
    CONCEPT_EXPLANATIONS = {
        'savings_rate': {
            'title': 'Savings Rate',
            'description': 'Your savings rate is the percentage of your income that you save rather than spend.',
            'why_it_matters': 'A higher savings rate helps you build wealth faster and reach financial goals sooner.',
            'good_benchmark': 'Financial experts recommend saving at least 15-20% of your income.',
            'how_to_improve': [
                'Set up automatic transfers to savings',
                'Reduce discretionary spending',
                'Increase income through side hustles'
            ]
        },
        'emergency_fund': {
            'title': 'Emergency Fund',
            'description': 'An emergency fund is money set aside for unexpected expenses like medical bills or job loss.',
            'why_it_matters': 'It prevents you from going into debt when emergencies happen.',
            'good_benchmark': 'Aim for 3-6 months of essential expenses.',
            'how_to_improve': [
                'Start with a goal of $1,000',
                'Build up to one month of expenses',
                'Eventually reach 3-6 months'
            ]
        },
        'budget_adherence': {
            'title': 'Budget Adherence',
            'description': 'How well you stick to the spending limits you set for yourself.',
            'why_it_matters': 'Staying within budget helps you achieve your financial goals.',
            'good_benchmark': 'Aim to stay within 90% of your budget consistently.',
            'how_to_improve': [
                'Set realistic budget amounts',
                'Track spending weekly',
                'Adjust budgets based on actual spending'
            ]
        },
        'spending_volatility': {
            'title': 'Spending Volatility',
            'description': 'How much your spending varies from month to month.',
            'why_it_matters': 'High volatility makes budgeting harder and can indicate impulsive spending.',
            'good_benchmark': 'Keep monthly spending within 10-15% of your average.',
            'how_to_improve': [
                'Plan large purchases in advance',
                'Build an emergency fund for unexpected expenses',
                'Review and reduce discretionary spending'
            ]
        },
        'debt_ratio': {
            'title': 'Debt-to-Income Ratio',
            'description': 'The percentage of your income that goes toward debt payments.',
            'why_it_matters': 'Lower ratios mean more money available for saving and investing.',
            'good_benchmark': 'Keep debt payments under 20% of your income.',
            'how_to_improve': [
                'Pay off high-interest debt first',
                'Avoid taking on new debt',
                'Consider debt consolidation'
            ]
        },
        'subscription_spending': {
            'title': 'Subscription Spending',
            'description': 'Recurring monthly charges for services like streaming, software, and memberships.',
            'why_it_matters': 'Small monthly charges add up to significant annual costs.',
            'good_benchmark': 'Keep subscription spending under 5-10% of your income.',
            'how_to_improve': [
                'Audit all subscriptions quarterly',
                'Cancel unused services',
                'Look for annual payment discounts'
            ]
        },
        'health_score': {
            'title': 'Financial Health Score',
            'description': 'A composite score based on savings rate, spending patterns, budget adherence, and more.',
            'why_it_matters': 'It gives you a quick overview of your overall financial wellness.',
            'good_benchmark': 'Scores above 70 indicate good financial health.',
            'how_to_improve': [
                'Focus on the lowest-scoring components',
                'Track your score over time',
                'Set specific improvement goals'
            ]
        }
    }
    
    def __init__(self, llm_client: Optional[LLMClient] = None):
        self.llm = llm_client or get_llm_client()
    
    def explain_concept(self, concept: str) -> Dict[str, Any]:
        """
        Explain a financial concept
        
        Args:
            concept: Concept name
            
        Returns:
            Explanation dictionary
        """
        concept_lower = concept.lower().replace(' ', '_')
        
        if concept_lower in self.CONCEPT_EXPLANATIONS:
            return self.CONCEPT_EXPLANATIONS[concept_lower]
        
        # Generate explanation using LLM
        return self._generate_concept_explanation(concept)
    
    def _generate_concept_explanation(self, concept: str) -> Dict[str, Any]:
        """Generate concept explanation using LLM"""
        system_prompt = """You are a financial education expert. Explain the concept clearly and concisely. 
Provide practical context for why it matters."""
        
        prompt = f"Explain the financial concept: {concept}"
        
        try:
            explanation = self.llm.complete(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.3
            )
            
            return {
                'title': concept.title(),
                'description': explanation,
                'why_it_matters': 'Understanding this concept helps you make better financial decisions.',
                'good_benchmark': 'Consult a financial advisor for personalized benchmarks.',
                'how_to_improve': ['Research more about this topic', 'Consult with a financial advisor']
            }
        except Exception as e:
            logger.error(f"Error generating explanation: {e}")
            return {
                'title': concept.title(),
                'description': f"Information about {concept} is not available.",
                'error': str(e)
            }
    
    def explain_recommendation(
        self,
        recommendation: Dict[str, Any],
        user_context: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Explain why a recommendation was made
        
        Args:
            recommendation: Recommendation dictionary
            user_context: Optional user context
            
        Returns:
            Natural language explanation
        """
        rec_type = recommendation.get('type', 'general')
        title = recommendation.get('title', 'Recommendation')
        description = recommendation.get('description', '')
        action = recommendation.get('action', '')
        
        explanation = f"**{title}**\n\n"
        explanation += f"{description}\n\n"
        
        if action:
            explanation += f"**Recommended Action:** {action}\n\n"
        
        # Add type-specific context
        if rec_type == 'spending_concentration':
            explanation += "This insight was generated because a significant portion of your spending is concentrated in one category. "
            explanation += "Diversifying your spending or reducing this category can improve your financial flexibility."
        
        elif rec_type == 'low_savings':
            explanation += "Your savings rate is below recommended levels. "
            explanation += "Building a savings habit is crucial for long-term financial security and achieving your goals."
        
        elif rec_type == 'budget_exceeded':
            explanation += "You've spent more than planned in this category. "
            explanation += "Review your recent transactions to understand what drove the overspending."
        
        elif rec_type == 'subscription_audit':
            explanation += "Recurring subscriptions can silently drain your budget. "
            explanation += "Many people forget about subscriptions they no longer use."
        
        return explanation
    
    def explain_anomaly(
        self,
        anomaly: Dict[str, Any],
        user_context: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Explain an detected anomaly
        
        Args:
            anomaly: Anomaly dictionary
            user_context: Optional user context
            
        Returns:
            Natural language explanation
        """
        anomaly_type = anomaly.get('type', 'unknown')
        severity = anomaly.get('severity', 'low')
        message = anomaly.get('message', '')
        
        explanation = f"**{anomaly_type.replace('_', ' ').title()}** (Severity: {severity.upper()})\n\n"
        explanation += f"{message}\n\n"
        
        # Add type-specific explanation
        if anomaly_type == 'unusual_amount':
            explanation += "This transaction stands out because the amount is significantly different from your typical spending in this category. "
            explanation += "Please verify this is a legitimate charge."
        
        elif anomaly_type == 'increased_frequency':
            explanation += "You've been making purchases at this merchant more frequently than usual. "
            explanation += "This could indicate a new habit or potential issue."
        
        elif anomaly_type == 'new_merchant':
            explanation += "This is your first transaction with this merchant. "
            explanation += "Make sure you recognize this purchase."
        
        elif anomaly_type == 'category_increased':
            explanation += "Your spending in this category has increased significantly compared to your typical pattern."
        
        return explanation
    
    def explain_health_score_component(
        self,
        component: str,
        score: float
    ) -> str:
        """
        Explain a health score component
        
        Args:
            component: Component name
            score: Component score
            
        Returns:
            Natural language explanation
        """
        concept = self.explain_concept(component)
        
        explanation = f"**{concept['title']}: {score:.0f}/100**\n\n"
        explanation += f"{concept['description']}\n\n"
        
        # Add score interpretation
        if score >= 80:
            explanation += "✅ **Excellent!** You're doing great in this area.\n\n"
        elif score >= 60:
            explanation += "⚠️ **Good, but room for improvement.**\n\n"
        elif score >= 40:
            explanation += "⚠️ **Needs attention.** Focus on improving this area.\n\n"
        else:
            explanation += "🚨 **Critical.** This area needs immediate attention.\n\n"
        
        explanation += f"**Why it matters:** {concept['why_it_matters']}\n\n"
        explanation += f"**Benchmark:** {concept['good_benchmark']}\n\n"
        
        if concept.get('how_to_improve'):
            explanation += "**How to improve:**\n"
            for tip in concept['how_to_improve']:
                explanation += f"- {tip}\n"
        
        return explanation
    
    def answer_general_question(self, question: str) -> str:
        """
        Answer a general financial question
        
        Args:
            question: User's question
            
        Returns:
            Natural language answer
        """
        system_prompt = """You are a knowledgeable financial advisor. Answer questions clearly and accurately. 
Provide practical advice when appropriate. If you're unsure about something, say so."""
        
        try:
            answer = self.llm.complete(
                prompt=question,
                system_prompt=system_prompt,
                temperature=0.3,
                max_tokens=800
            )
            return answer
        except Exception as e:
            logger.error(f"Error answering question: {e}")
            return "I'm sorry, I couldn't generate an answer at this time. Please try again later."
    
    def get_available_concepts(self) -> Dict[str, str]:
        """Get list of available concepts"""
        return {
            key: value['title']
            for key, value in self.CONCEPT_EXPLANATIONS.items()
        }


# Global agent instance
_explanation_agent: Optional[ExplanationAgent] = None


def get_explanation_agent(llm_client: Optional[LLMClient] = None) -> ExplanationAgent:
    """Get or create global explanation agent"""
    global _explanation_agent
    if _explanation_agent is None:
        _explanation_agent = ExplanationAgent(llm_client)
    return _explanation_agent
