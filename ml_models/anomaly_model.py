"""
AI Personal Finance Manager - Anomaly Detection Model

Uses Isolation Forest for detecting anomalous transactions.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, date, timedelta
import pickle
import os

from utils.logger import get_logger


logger = get_logger(__name__)


class AnomalyDetectionModel:
    """
    Anomaly detection using Isolation Forest
    """
    
    def __init__(
        self,
        contamination: float = 0.05,
        random_state: int = 42,
        cache_dir: str = "data/models"
    ):
        self.contamination = contamination
        self.random_state = random_state
        self.cache_dir = cache_dir
        self.model = None
        self.feature_columns = None
        self._is_fitted = False
    
    def _get_model(self):
        """Get or create Isolation Forest model"""
        if self.model is None:
            try:
                from sklearn.ensemble import IsolationForest
                self.model = IsolationForest(
                    contamination=self.contamination,
                    random_state=self.random_state,
                    n_estimators=100
                )
            except ImportError:
                logger.error("scikit-learn not installed")
                raise
        
        return self.model
    
    def _extract_features(
        self,
        transactions: List[Dict[str, Any]]
    ) -> pd.DataFrame:
        """Extract features from transactions for anomaly detection"""
        features = []
        
        for tx in transactions:
            feature_dict = {
                'amount': tx.get('amount', 0),
                'hour_of_day': 12,  # Default if no time info
                'day_of_week': 0,
                'day_of_month': 15,
                'is_weekend': 0,
                'is_month_start': 0,
                'is_month_end': 0,
            }
            
            # Extract date features
            date_val = tx.get('date')
            if date_val:
                if isinstance(date_val, str):
                    try:
                        date_val = datetime.fromisoformat(date_val).date()
                    except:
                        date_val = None
                
                if isinstance(date_val, date):
                    feature_dict['day_of_week'] = date_val.weekday()
                    feature_dict['day_of_month'] = date_val.day
                    feature_dict['is_weekend'] = 1 if date_val.weekday() >= 5 else 0
                    feature_dict['is_month_start'] = 1 if date_val.day <= 5 else 0
                    feature_dict['is_month_end'] = 1 if date_val.day >= 25 else 0
            
            # Amount-based features
            amount = feature_dict['amount']
            feature_dict['amount_log'] = np.log1p(amount)
            feature_dict['is_large_amount'] = 1 if amount > 500 else 0
            feature_dict['is_small_amount'] = 1 if amount < 10 else 0
            
            features.append(feature_dict)
        
        df = pd.DataFrame(features)
        
        # Store feature columns
        if self.feature_columns is None:
            self.feature_columns = df.columns.tolist()
        
        return df
    
    def fit(self, transactions: List[Dict[str, Any]]) -> 'AnomalyDetectionModel':
        """
        Fit the anomaly detection model
        
        Args:
            transactions: List of transaction dictionaries
            
        Returns:
            Self
        """
        if len(transactions) < 10:
            logger.warning("Insufficient data for anomaly detection model")
            return self
        
        # Extract features
        X = self._extract_features(transactions)
        
        # Fit model
        model = self._get_model()
        model.fit(X)
        
        self._is_fitted = True
        
        logger.info(f"Fitted anomaly detection model on {len(transactions)} transactions")
        
        return self
    
    def predict(
        self,
        transactions: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Predict anomalies in transactions
        
        Args:
            transactions: List of transaction dictionaries
            
        Returns:
            List of predictions with anomaly scores
        """
        if not self._is_fitted:
            logger.warning("Model not fitted, fitting on provided data")
            self.fit(transactions)
        
        if len(transactions) == 0:
            return []
        
        # Extract features
        X = self._extract_features(transactions)
        
        # Get predictions
        model = self._get_model()
        predictions = model.predict(X)
        scores = model.score_samples(X)
        
        # Format results
        results = []
        for i, tx in enumerate(transactions):
            is_anomaly = predictions[i] == -1
            anomaly_score = -scores[i]  # Higher = more anomalous
            
            results.append({
                'transaction': tx,
                'is_anomaly': is_anomaly,
                'anomaly_score': round(anomaly_score, 4),
                'confidence': round(min(anomaly_score * 2, 1.0), 3) if is_anomaly else 0.0
            })
        
        return results
    
    def detect_anomalies(
        self,
        transactions: List[Dict[str, Any]],
        threshold: Optional[float] = None
    ) -> List[Dict[str, Any]]:
        """
        Detect anomalous transactions
        
        Args:
            transactions: List of transaction dictionaries
            threshold: Optional custom threshold
            
        Returns:
            List of anomalous transactions
        """
        predictions = self.predict(transactions)
        
        if threshold is not None:
            anomalies = [p for p in predictions if p['anomaly_score'] > threshold]
        else:
            anomalies = [p for p in predictions if p['is_anomaly']]
        
        # Sort by anomaly score
        anomalies.sort(key=lambda x: x['anomaly_score'], reverse=True)
        
        return anomalies
    
    def get_anomaly_explanation(
        self,
        transaction: Dict[str, Any],
        baseline_transactions: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Explain why a transaction is anomalous
        
        Args:
            transaction: The anomalous transaction
            baseline_transactions: Normal transactions for comparison
            
        Returns:
            Explanation dictionary
        """
        if not baseline_transactions:
            return {'reason': 'Insufficient baseline data'}
        
        explanations = []
        
        # Compare amount
        tx_amount = transaction.get('amount', 0)
        baseline_amounts = [t.get('amount', 0) for t in baseline_transactions]
        
        avg_amount = np.mean(baseline_amounts)
        std_amount = np.std(baseline_amounts)
        
        if std_amount > 0:
            z_score = (tx_amount - avg_amount) / std_amount
            
            if z_score > 2:
                explanations.append({
                    'factor': 'amount',
                    'description': f"Amount is {z_score:.1f} standard deviations above average",
                    'severity': 'high' if z_score > 3 else 'medium'
                })
            elif z_score < -2:
                explanations.append({
                    'factor': 'amount',
                    'description': f"Amount is unusually low compared to typical transactions",
                    'severity': 'low'
                })
        
        # Compare timing (if date available)
        tx_date = transaction.get('date')
        if tx_date and baseline_transactions:
            baseline_dates = []
            for t in baseline_transactions:
                d = t.get('date')
                if d:
                    if isinstance(d, str):
                        try:
                            d = datetime.fromisoformat(d).date()
                        except:
                            continue
                    if isinstance(d, date):
                        baseline_dates.append(d.weekday())
            
            if baseline_dates and isinstance(tx_date, (date, str)):
                if isinstance(tx_date, str):
                    try:
                        tx_date = datetime.fromisoformat(tx_date).date()
                    except:
                        tx_date = None
                
                if tx_date:
                    tx_dow = tx_date.weekday()
                    dow_counts = pd.Series(baseline_dates).value_counts()
                    
                    if tx_dow not in dow_counts.index or dow_counts[tx_dow] < len(baseline_dates) * 0.05:
                        day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 
                                   'Friday', 'Saturday', 'Sunday']
                        explanations.append({
                            'factor': 'timing',
                            'description': f"Transaction on {day_names[tx_dow]} is unusual",
                            'severity': 'low'
                        })
        
        # Check merchant rarity
        tx_merchant = transaction.get('merchant', '')
        if tx_merchant:
            merchant_counts = pd.Series([t.get('merchant', '') for t in baseline_transactions]).value_counts()
            
            if tx_merchant not in merchant_counts.index:
                explanations.append({
                    'factor': 'merchant',
                    'description': f"First transaction at {tx_merchant}",
                    'severity': 'low'
                })
        
        return {
            'is_anomalous': len(explanations) > 0,
            'explanations': explanations,
            'primary_reason': explanations[0]['description'] if explanations else None
        }
    
    def save_model(self, path: Optional[str] = None):
        """Save model state"""
        if path is None:
            path = os.path.join(self.cache_dir, 'anomaly_model.pkl')
        
        os.makedirs(os.path.dirname(path), exist_ok=True)
        
        state = {
            'model': self.model,
            'feature_columns': self.feature_columns,
            'contamination': self.contamination,
            'is_fitted': self._is_fitted
        }
        
        with open(path, 'wb') as f:
            pickle.dump(state, f)
        
        logger.info(f"Saved anomaly detection model to {path}")
    
    def load_model(self, path: Optional[str] = None) -> bool:
        """Load model state"""
        if path is None:
            path = os.path.join(self.cache_dir, 'anomaly_model.pkl')
        
        if os.path.exists(path):
            with open(path, 'rb') as f:
                state = pickle.load(f)
            
            self.model = state.get('model')
            self.feature_columns = state.get('feature_columns')
            self.contamination = state.get('contamination', self.contamination)
            self._is_fitted = state.get('is_fitted', False)
            
            logger.info(f"Loaded anomaly detection model from {path}")
            return True
        
        return False


# Global model instance
_anomaly_model: Optional[AnomalyDetectionModel] = None


def get_anomaly_model(
    contamination: float = 0.05
) -> AnomalyDetectionModel:
    """Get or create global anomaly detection model"""
    global _anomaly_model
    if _anomaly_model is None:
        _anomaly_model = AnomalyDetectionModel(contamination=contamination)
    return _anomaly_model
