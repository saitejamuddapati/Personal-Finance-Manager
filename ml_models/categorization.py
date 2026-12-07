"""
AI Personal Finance Manager - Transaction Categorization Model

Uses sentence transformers for embedding-based transaction categorization.
"""

import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict
import pickle
import os

from utils.logger import get_logger


logger = get_logger(__name__)


class CategorizationModel:
    """
    Transaction categorization using sentence embeddings
    """
    
    # Default categories
    DEFAULT_CATEGORIES = [
        'Food & Dining',
        'Shopping',
        'Transportation',
        'Travel',
        'Bills & Utilities',
        'Subscriptions',
        'Entertainment',
        'Health & Fitness',
        'Education',
        'Income',
        'Transfer',
        'Other'
    ]
    
    # Category training examples
    CATEGORY_EXAMPLES = {
        'Food & Dining': [
            'restaurant dinner lunch breakfast cafe coffee shop bakery',
            'mcdonalds burger king wendys taco bell chipotle subway',
            'pizza sushi grill kitchen dining food meal',
            'starbucks dunkin coffee espresso latte',
            'doordash ubereats grubhub delivery food'
        ],
        'Shopping': [
            'retail store shop market mall outlet clothing fashion',
            'amazon walmart target costco best buy online purchase',
            'grocery supermarket convenience store pharmacy drugstore',
            'electronics appliances home goods furniture',
            'clothing shoes accessories apparel'
        ],
        'Transportation': [
            'gas fuel petrol station shell exxon chevron bp mobil',
            'uber lyft taxi cab rideshare car service',
            'parking garage meter toll road bridge',
            'bus train subway metro transit public transportation',
            'car rental vehicle lease auto payment'
        ],
        'Travel': [
            'airline flight ticket booking reservation hotel lodging',
            'airbnb vacation rental trip tourism travel agency',
            'expedia booking.com hotels.com kayak tripadvisor',
            'cruise resort spa vacation package tour',
            'rental car while traveling baggage fee'
        ],
        'Bills & Utilities': [
            'electric gas water sewer utility bill payment',
            'internet broadband cable phone mobile cell',
            'insurance premium health auto home life',
            'pge con edison duke energy at&t verizon comcast',
            'waste trash recycling sanitation'
        ],
        'Subscriptions': [
            'netflix spotify hulu disney+ hbo max streaming',
            'amazon prime membership monthly subscription recurring',
            'software license adobe microsoft office 365',
            'gym fitness club membership dues',
            'magazine newspaper digital subscription'
        ],
        'Entertainment': [
            'movie theater cinema concert event ticket show',
            'game gaming video game entertainment fun',
            'music streaming download album song',
            'sports event game ticket stadium arena',
            'amusement park museum zoo aquarium'
        ],
        'Health & Fitness': [
            'gym fitness workout exercise training personal trainer',
            'pharmacy cvs walgreens prescription medication',
            'doctor physician dentist optometrist medical',
            'health insurance copay deductible',
            'vitamins supplements wellness health products'
        ],
        'Education': [
            'tuition school university college course fee',
            'book textbook educational material supplies',
            'student loan payment education debt',
            'online course learning platform training',
            'tutoring educational service workshop'
        ],
        'Income': [
            'payroll salary wage direct deposit paycheck',
            'deposit credit payment received refund reimbursement',
            'dividend interest investment return',
            'freelance consulting side hustle income',
            'gift received bonus commission'
        ],
        'Transfer': [
            'transfer wire ach zelle venmo paypal',
            'move money between accounts internal transfer',
            'investment contribution retirement account deposit',
            'savings transfer automatic recurring',
            'payment to credit card loan payment'
        ],
        'Other': [
            'miscellaneous uncategorized general expense',
            'cash withdrawal atm fee bank charge',
            'charity donation gift contribution',
            'tax payment government fee fine',
            'professional service legal accounting'
        ]
    }
    
    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        similarity_threshold: float = 0.75,
        cache_dir: str = "data/models"
    ):
        self.model_name = model_name
        self.similarity_threshold = similarity_threshold
        self.cache_dir = cache_dir
        self.model = None
        self.category_embeddings: Dict[str, np.ndarray] = {}
        self._initialized = False
    
    def _load_model(self):
        """Load the sentence transformer model"""
        if self.model is None:
            try:
                from sentence_transformers import SentenceTransformer
                logger.info(f"Loading sentence transformer model: {self.model_name}")
                self.model = SentenceTransformer(self.model_name)
            except ImportError:
                logger.error("sentence-transformers not installed. Using fallback categorization.")
                self.model = None
    
    def initialize(self):
        """Initialize the model and category embeddings"""
        if self._initialized:
            return
        
        self._load_model()
        
        if self.model is not None:
            # Pre-compute category embeddings
            for category, examples in self.CATEGORY_EXAMPLES.items():
                combined_text = " ".join(examples)
                embedding = self.model.encode(combined_text)
                self.category_embeddings[category] = embedding
            
            logger.info(f"Initialized categorization model with {len(self.category_embeddings)} categories")
        
        self._initialized = True
    
    def categorize(
        self,
        description: str,
        amount: float = 0,
        return_confidence: bool = True
    ) -> Tuple[str, Optional[float]]:
        """
        Categorize a transaction
        
        Args:
            description: Transaction description
            amount: Transaction amount
            return_confidence: Whether to return confidence score
            
        Returns:
            Tuple of (category, confidence)
        """
        self.initialize()
        
        if not description or self.model is None:
            # Fallback to keyword-based categorization
            return self._keyword_categorize(description), None
        
        # Encode transaction description
        transaction_embedding = self.model.encode(description.lower())
        
        # Calculate similarities with all categories
        similarities = {}
        for category, cat_embedding in self.category_embeddings.items():
            similarity = self._cosine_similarity(transaction_embedding, cat_embedding)
            similarities[category] = similarity
        
        # Get best matching category
        best_category = max(similarities, key=similarities.get)
        best_score = similarities[best_category]
        
        # Check if score meets threshold
        if best_score < self.similarity_threshold:
            best_category = 'Other'
        
        if return_confidence:
            return best_category, round(best_score, 3)
        
        return best_category, None
    
    def categorize_batch(
        self,
        descriptions: List[str],
        amounts: Optional[List[float]] = None
    ) -> List[Tuple[str, float]]:
        """
        Categorize multiple transactions
        
        Args:
            descriptions: List of transaction descriptions
            amounts: Optional list of amounts
            
        Returns:
            List of (category, confidence) tuples
        """
        self.initialize()
        
        if amounts is None:
            amounts = [0] * len(descriptions)
        
        results = []
        for desc, amount in zip(descriptions, amounts):
            category, confidence = self.categorize(desc, amount)
            results.append((category, confidence or 0.0))
        
        return results
    
    def _cosine_similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        """Calculate cosine similarity between two vectors"""
        return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
    
    def _keyword_categorize(self, description: str) -> str:
        """Fallback keyword-based categorization"""
        if not description:
            return 'Other'
        
        desc_lower = description.lower()
        
        # Check each category's keywords
        category_scores = defaultdict(int)
        
        for category, examples in self.CATEGORY_EXAMPLES.items():
            for example in examples:
                for keyword in example.split():
                    if keyword in desc_lower:
                        category_scores[category] += 1
        
        if category_scores:
            return max(category_scores, key=category_scores.get)
        
        return 'Other'
    
    def add_category_examples(self, category: str, examples: List[str]):
        """Add training examples for a category"""
        if category not in self.CATEGORY_EXAMPLES:
            self.CATEGORY_EXAMPLES[category] = []
        
        self.CATEGORY_EXAMPLES[category].extend(examples)
        
        # Re-compute embedding if model is loaded
        if self.model is not None:
            combined_text = " ".join(self.CATEGORY_EXAMPLES[category])
            self.category_embeddings[category] = self.model.encode(combined_text)
    
    def get_category_confidence_distribution(
        self,
        description: str
    ) -> Dict[str, float]:
        """Get confidence scores for all categories"""
        self.initialize()
        
        if not description or self.model is None:
            return {cat: 0.0 for cat in self.DEFAULT_CATEGORIES}
        
        transaction_embedding = self.model.encode(description.lower())
        
        similarities = {}
        for category, cat_embedding in self.category_embeddings.items():
            similarity = self._cosine_similarity(transaction_embedding, cat_embedding)
            similarities[category] = round(similarity, 3)
        
        return similarities
    
    def save_model(self, path: Optional[str] = None):
        """Save model state"""
        if path is None:
            path = os.path.join(self.cache_dir, 'categorization_model.pkl')
        
        os.makedirs(os.path.dirname(path), exist_ok=True)
        
        state = {
            'category_embeddings': self.category_embeddings,
            'category_examples': self.CATEGORY_EXAMPLES,
            'similarity_threshold': self.similarity_threshold
        }
        
        with open(path, 'wb') as f:
            pickle.dump(state, f)
        
        logger.info(f"Saved categorization model to {path}")
    
    def load_model(self, path: Optional[str] = None):
        """Load model state"""
        if path is None:
            path = os.path.join(self.cache_dir, 'categorization_model.pkl')
        
        if os.path.exists(path):
            with open(path, 'rb') as f:
                state = pickle.load(f)
            
            self.category_embeddings = state.get('category_embeddings', {})
            self.CATEGORY_EXAMPLES = state.get('category_examples', self.CATEGORY_EXAMPLES)
            self.similarity_threshold = state.get('similarity_threshold', self.similarity_threshold)
            
            logger.info(f"Loaded categorization model from {path}")
            return True
        
        return False


# Global model instance
_categorization_model: Optional[CategorizationModel] = None


def get_categorization_model(
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
) -> CategorizationModel:
    """Get or create global categorization model"""
    global _categorization_model
    if _categorization_model is None:
        _categorization_model = CategorizationModel(model_name)
        _categorization_model.initialize()
    return _categorization_model
