"""
AI Personal Finance Manager - Intent Agent

Classifies user queries into actionable intents.
"""

import re
from typing import Dict, Any, Optional, List
from enum import Enum

from .llm_client import LLMClient, get_llm_client
from utils.logger import get_logger


logger = get_logger(__name__)


class IntentType(Enum):
    """Types of user intents"""
    SPENDING_QUERY = "spending_query"
    INCOME_QUERY = "income_query"
    BUDGET_QUERY = "budget_query"
    CATEGORY_QUERY = "category_query"
    TREND_QUERY = "trend_query"
    COMPARISON_QUERY = "comparison_query"
    ANOMALY_QUERY = "anomaly_query"
    SUBSCRIPTION_QUERY = "subscription_query"
    SAVING_ADVICE = "saving_advice"
    FORECAST_QUERY = "forecast_query"
    GENERAL_ADVICE = "general_advice"
    GREETING = "greeting"
    UNKNOWN = "unknown"


class IntentAgent:
    """Agent for classifying user intents"""
    
    # Intent patterns for rule-based classification
    INTENT_PATTERNS = {
        IntentType.SPENDING_QUERY: [
            r'how much did i spend',
            r'what did i spend',
            r'spending on',
            r'total spending',
            r'expenses',
            r'how much (have|did) (i|we) (spent|spend)',
            r'show (me )?my spending',
        ],
        IntentType.INCOME_QUERY: [
            r'how much (did|have) (i|we) (make|earn|receive)',
            r'what is my income',
            r'total income',
            r'earnings',
            r'salary',
            r'deposits',
        ],
        IntentType.BUDGET_QUERY: [
            r'how am i doing on (my )?budget',
            r'budget status',
            r'am i over budget',
            r'budget for',
            r'set a budget',
            r'my budget',
        ],
        IntentType.CATEGORY_QUERY: [
            r'spending on (.+)',
            r'how much on (.+)',
            r'category',
            r'what categories',
            r'breakdown by',
        ],
        IntentType.TREND_QUERY: [
            r'trend',
            r'how has my spending changed',
            r'over time',
            r'compare months',
            r'spending pattern',
            r'going up or down',
        ],
        IntentType.COMPARISON_QUERY: [
            r'compare',
            r'vs',
            r'versus',
            r'difference between',
            r'this month vs',
            r'last month',
        ],
        IntentType.ANOMALY_QUERY: [
            r'anomal',
            r'unusual',
            r'suspicious',
            r'strange transaction',
            r'what looks wrong',
            r'anything weird',
        ],
        IntentType.SUBSCRIPTION_QUERY: [
            r'subscription',
            r'recurring',
            r'monthly charge',
            r'netflix|spotify|amazon prime',
            r'what am i subscribed to',
        ],
        IntentType.SAVING_ADVICE: [
            r'how can i save',
            r'saving (tips|advice)',
            r'reduce spending',
            r'cut costs',
            r'spend less',
            r'where can i save',
        ],
        IntentType.FORECAST_QUERY: [
            r'forecast',
            r'predict',
            r'will i have enough',
            r'next month',
            r'future spending',
            r'projection',
        ],
        IntentType.GREETING: [
            r'^hi$',
            r'^hello$',
            r'^hey$',
            r'^good morning',
            r'^good afternoon',
            r'^good evening',
            r'how are you',
        ],
    }
    
    def __init__(self, llm_client: Optional[LLMClient] = None):
        self.llm = llm_client or get_llm_client()
    
    def classify_intent(self, query: str) -> Dict[str, Any]:
        """
        Classify user query intent
        
        Args:
            query: User's natural language query
            
        Returns:
            Intent classification result
        """
        query_lower = query.lower().strip()
        
        # Try rule-based classification first
        rule_result = self._rule_based_classify(query_lower)
        if rule_result['confidence'] > 0.8:
            return rule_result
        
        # Fall back to LLM-based classification
        llm_result = self._llm_classify(query)
        
        # Combine results if rule-based had some confidence
        if rule_result['confidence'] > 0.3:
            if rule_result['intent'] == llm_result['intent']:
                llm_result['confidence'] = min(1.0, llm_result['confidence'] + 0.1)
        
        return llm_result
    
    def _rule_based_classify(self, query: str) -> Dict[str, Any]:
        """Rule-based intent classification"""
        best_intent = IntentType.UNKNOWN
        best_score = 0
        
        for intent, patterns in self.INTENT_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, query):
                    # Calculate score based on match quality
                    match = re.search(pattern, query)
                    score = 0.7 + (0.3 * len(match.group(0)) / len(query))
                    
                    if score > best_score:
                        best_score = score
                        best_intent = intent
        
        return {
            'intent': best_intent.value,
            'confidence': round(best_score, 3),
            'method': 'rule_based',
            'extracted_entities': self._extract_entities(query)
        }
    
    def _llm_classify(self, query: str) -> Dict[str, Any]:
        """LLM-based intent classification"""
        system_prompt = """You are an intent classification system for a personal finance AI assistant.
Classify the user's query into one of these intents:
- spending_query: Questions about spending amounts
- income_query: Questions about income/earnings
- budget_query: Questions about budgets or budget status
- category_query: Questions about specific spending categories
- trend_query: Questions about spending trends over time
- comparison_query: Questions comparing periods or categories
- anomaly_query: Questions about unusual transactions
- subscription_query: Questions about recurring payments
- saving_advice: Requests for saving money advice
- forecast_query: Questions about future spending predictions
- general_advice: General financial advice requests
- greeting: Simple greetings
- unknown: Unclear intent

Respond with JSON in this format:
{"intent": "intent_name", "confidence": 0.95, "entities": {"time_period": "...", "category": "..."}}"""

        try:
            result = self.llm.json_complete(
                prompt=f"Classify this query: '{query}'",
                system_prompt=system_prompt,
                temperature=0.1
            )
            
            intent = result.get('intent', 'unknown')
            confidence = result.get('confidence', 0.5)
            entities = result.get('entities', {})
            
            # Validate intent
            try:
                IntentType(intent)
            except ValueError:
                intent = IntentType.UNKNOWN.value
            
            return {
                'intent': intent,
                'confidence': round(confidence, 3),
                'method': 'llm',
                'extracted_entities': entities
            }
            
        except Exception as e:
            logger.error(f"LLM classification error: {e}")
            return {
                'intent': IntentType.UNKNOWN.value,
                'confidence': 0.0,
                'method': 'llm_failed',
                'extracted_entities': {}
            }
    
    def _extract_entities(self, query: str) -> Dict[str, Any]:
        """Extract entities from query"""
        entities = {}
        
        # Extract time periods
        time_patterns = {
            'today': r'\btoday\b',
            'yesterday': r'\byesterday\b',
            'this_week': r'\bthis week\b',
            'this_month': r'\bthis month\b',
            'last_month': r'\blast month\b',
            'this_year': r'\bthis year\b',
            'last_year': r'\blast year\b',
        }
        
        for period, pattern in time_patterns.items():
            if re.search(pattern, query):
                entities['time_period'] = period
                break
        
        # Extract categories (common ones)
        category_keywords = [
            'food', 'dining', 'restaurant', 'grocery',
            'shopping', 'retail',
            'transportation', 'gas', 'uber',
            'entertainment', 'movie',
            'bills', 'utilities',
            'travel',
            'health', 'fitness',
            'subscription'
        ]
        
        for keyword in category_keywords:
            if keyword in query:
                entities['category'] = keyword
                break
        
        # Extract amounts
        amount_match = re.search(r'\$?([\d,]+(?:\.\d{2})?)', query)
        if amount_match:
            entities['amount'] = amount_match.group(1)
        
        return entities
    
    def get_intent_description(self, intent: str) -> str:
        """Get human-readable description of intent"""
        descriptions = {
            'spending_query': 'Query about spending amounts',
            'income_query': 'Query about income or earnings',
            'budget_query': 'Query about budget status',
            'category_query': 'Query about specific category spending',
            'trend_query': 'Query about spending trends',
            'comparison_query': 'Query comparing time periods',
            'anomaly_query': 'Query about unusual transactions',
            'subscription_query': 'Query about subscriptions',
            'saving_advice': 'Request for saving advice',
            'forecast_query': 'Query about future spending',
            'general_advice': 'General financial advice request',
            'greeting': 'Greeting',
            'unknown': 'Unknown intent'
        }
        
        return descriptions.get(intent, 'Unknown intent')


# Global agent instance
_intent_agent: Optional[IntentAgent] = None


def get_intent_agent(llm_client: Optional[LLMClient] = None) -> IntentAgent:
    """Get or create global intent agent"""
    global _intent_agent
    if _intent_agent is None:
        _intent_agent = IntentAgent(llm_client)
    return _intent_agent
