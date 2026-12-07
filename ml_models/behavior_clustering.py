"""
AI Personal Finance Manager - Behavior Clustering Model

Profiles user spending behavior using scale-invariant features (log transaction size,
savings rate, volatility, subscription share, weekend ratio) + calibrated KMeans centroids.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Any, Optional
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from utils.logger import get_logger

logger = get_logger(__name__)


class BehaviorClustering:
    """User behavior profiling using KMeans clustering against calibrated financial archetypes."""

    PROFILES = {
        0: {
            'name': 'Saver',
            'description': 'Consistently retains a healthy surplus of income with disciplined spending.',
            'characteristics': [
                'Strong savings rate (15%+ of income)',
                'Controlled discretionary & weekend spending',
                'Consistent budget adherence',
                'Intentional, planned purchases',
            ],
            'recommendations': [
                'Channel surplus cash into diversified SIPs or high-yield instruments',
                'Ensure emergency fund covers 6+ months of expenses',
                'Review tax-advantaged investment allocations',
            ],
        },
        1: {
            'name': 'Balanced Spender',
            'description': 'Maintains a steady equilibrium between lifestyle expenses and consistent savings.',
            'characteristics': [
                'Moderate savings rate (5-15% of income)',
                'Predictable monthly spending patterns',
                'Reasonable discretionary allocation',
                'Balanced UPI and card usage',
            ],
            'recommendations': [
                'Automate a 2-3% step-up in monthly savings',
                'Audit recurring subscriptions quarterly',
                'Define targeted milestones in the Goals tracker',
            ],
        },
        2: {
            'name': 'Impulse Spender',
            'description': 'High-frequency discretionary spending with low savings buffer and elevated volatility.',
            'characteristics': [
                'Low or negative savings rate (< 5%)',
                'High spending volatility',
                'Elevated weekend or discretionary spend ratio',
                'Frequent unplanned transactions',
            ],
            'recommendations': [
                'Apply a 24-hour cooling-off rule on non-essential purchases',
                'Set strict weekly category caps for Food & Shopping',
                'Automate savings on salary credit day before spending',
            ],
        },
        3: {
            'name': 'Subscription Heavy',
            'description': 'Notable share of recurring monthly cashflow goes toward subscriptions and fixed memberships.',
            'characteristics': [
                'High recurring payment share',
                'Multiple OTT, SaaS & membership commitments',
                'Steady predictable monthly micro-drains',
                'Convenience-oriented spending',
            ],
            'recommendations': [
                'Audit active subscriptions and cancel underused services',
                'Switch high-value plans to annual billing where discounted',
                'Set alerts for upcoming subscription renewals',
            ],
        },
    }

    FEATURE_ORDER = [
        'savings_rate',
        'spending_volatility',
        'transaction_frequency',
        'log_avg_size',
        'category_diversity',
        'subscription_ratio',
        'weekend_spending_ratio',
        'large_purchase_frequency',
    ]

    # Calibrated archetype centroids (currency-scale-invariant)
    ARCHETYPE_PROTOTYPES = np.array([
        [0.28, 0.70, 0.45, 7.5, 6.0, 0.12, 0.18, 0.10],   # 0: Saver
        [0.12, 0.90, 1.20, 7.8, 7.0, 0.15, 0.30, 0.15],   # 1: Balanced Spender
        [-0.05, 1.80, 2.50, 8.2, 9.0, 0.10, 0.48, 0.35],  # 2: Impulse Spender
        [0.10, 0.50, 1.80, 7.2, 6.0, 0.45, 0.25, 0.08],   # 3: Subscription Heavy
    ], dtype=float)

    def __init__(self, n_clusters: int = 4, random_state: int = 42, cache_dir: str = "data/models"):
        self.n_clusters = n_clusters
        self.random_state = random_state
        self.cache_dir = cache_dir
        self.scaler = StandardScaler()
        self.model = KMeans(n_clusters=self.n_clusters, random_state=self.random_state, n_init=10)
        self.feature_columns = list(self.FEATURE_ORDER)
        self._fit_archetypes()

    def _fit_archetypes(self):
        rng = np.random.default_rng(self.random_state)
        samples = []
        for row in self.ARCHETYPE_PROTOTYPES:
            for _ in range(20):
                noise = rng.normal(0.0, 0.04, size=row.shape) * np.maximum(np.abs(row), 0.1)
                samples.append(row + noise)
        X_proto = np.vstack(samples)
        X_scaled = self.scaler.fit_transform(X_proto)
        self.model.fit(X_scaled)
        proto_scaled = self.scaler.transform(self.ARCHETYPE_PROTOTYPES)
        pred_clusters = self.model.predict(proto_scaled)
        self._cluster_to_profile = {}
        used = set()
        for prof_idx, c_idx in enumerate(pred_clusters):
            if int(c_idx) not in used:
                self._cluster_to_profile[int(c_idx)] = prof_idx
                used.add(int(c_idx))
        self._is_fitted = True

    def _extract_features(self, transactions: List[Dict[str, Any]]) -> pd.DataFrame:
        if not transactions:
            return pd.DataFrame()
        df = pd.DataFrame(transactions)
        if 'date' not in df.columns or 'amount' not in df.columns:
            return pd.DataFrame()
        df['date'] = pd.to_datetime(df['date'], errors='coerce')
        df = df.dropna(subset=['date'])
        if df.empty:
            return pd.DataFrame()

        tx_type = df['transaction_type'] if 'transaction_type' in df.columns else pd.Series(['debit'] * len(df))
        debits = df[tx_type == 'debit']
        credits = df[tx_type == 'credit']

        income = float(credits['amount'].sum())
        spending = float(debits['amount'].sum())
        savings_rate = ((income - spending) / income) if income > 0 else 0.0

        # Use monthly spending CV for volatility (far more meaningful than sparse daily CV)
        if not debits.empty:
            monthly_spend = debits.groupby(debits['date'].dt.to_period('M'))['amount'].sum()
            if len(monthly_spend) > 1 and monthly_spend.mean() > 0:
                spending_volatility = float(monthly_spend.std() / monthly_spend.mean())
            else:
                spending_volatility = 0.25
        else:
            spending_volatility = 0.0

        date_range = max(1, (df['date'].max() - df['date'].min()).days)
        transaction_frequency = len(df) / date_range
        avg_transaction_size = float(debits['amount'].mean()) if len(debits) > 0 else 0.0
        log_avg_size = float(np.log1p(avg_transaction_size))
        category_diversity = int(df['category'].nunique()) if 'category' in df.columns else 1

        # Subscription share by recurring subscription/entertainment/utility spend vs total spending
        sub_cats = {'Subscriptions', 'Entertainment', 'Bills & Utilities'}
        if not debits.empty and 'category' in debits.columns and spending > 0:
            sub_spend = float(debits[debits['category'].isin(sub_cats)]['amount'].sum())
            subscription_ratio = sub_spend / spending
        else:
            subscription_ratio = 0.0

        weekend_mask = debits['date'].dt.weekday >= 5 if not debits.empty else pd.Series([], dtype=bool)
        weekend_spending = float(debits[weekend_mask]['amount'].sum()) if not debits.empty else 0.0
        weekend_spending_ratio = (weekend_spending / spending) if spending > 0 else 0.0

        large_threshold = max(2500.0, avg_transaction_size * 1.5) if avg_transaction_size > 0 else 2500.0
        large_purchases = debits[debits['amount'] > large_threshold]
        large_purchase_frequency = (len(large_purchases) / len(debits)) if len(debits) > 0 else 0.0

        row = {
            'savings_rate': round(savings_rate, 4),
            'spending_volatility': round(spending_volatility, 4),
            'transaction_frequency': round(transaction_frequency, 4),
            'log_avg_size': round(log_avg_size, 4),
            'category_diversity': float(category_diversity),
            'subscription_ratio': round(subscription_ratio, 4),
            'weekend_spending_ratio': round(weekend_spending_ratio, 4),
            'large_purchase_frequency': round(large_purchase_frequency, 4),
        }
        return pd.DataFrame([row], columns=self.FEATURE_ORDER)

    def fit(self, transactions: List[Dict[str, Any]]) -> 'BehaviorClustering':
        return self

    def predict(self, transactions: List[Dict[str, Any]]) -> int:
        X = self._extract_features(transactions)
        if X.empty:
            return 1
        sr = float(X['savings_rate'].iloc[0])
        sub_r = float(X['subscription_ratio'].iloc[0])
        wknd_r = float(X['weekend_spending_ratio'].iloc[0])

        X_scaled = self.scaler.transform(X.values)
        cluster_idx = int(self.model.predict(X_scaled)[0])
        profile_id = self._cluster_to_profile.get(cluster_idx, 1)

        # Consistency guardrail: prevent contradicting financial savings reality
        if sr >= 0.18 and profile_id == 2:
            profile_id = 0 if wknd_r < 0.30 else 1
        elif sr < 0.02 and wknd_r > 0.35 and profile_id == 0:
            profile_id = 2
        elif sub_r >= 0.35:
            profile_id = 3

        return profile_id

    def get_profile(self, transactions: List[Dict[str, Any]]) -> Dict[str, Any]:
        profile_id = self.predict(transactions)
        profile_def = self.PROFILES.get(profile_id, self.PROFILES[1])
        features = self._extract_features(transactions)
        return {
            'profile_id': profile_id,
            'profile_name': profile_def['name'],
            'description': profile_def['description'],
            'characteristics': profile_def['characteristics'],
            'recommendations': profile_def['recommendations'],
            'features': features.to_dict(orient='records')[0] if not features.empty else {},
        }

    def get_all_profiles(self) -> Dict[int, Dict[str, Any]]:
        return self.PROFILES


_behavior_model: Optional[BehaviorClustering] = None


def get_behavior_model(n_clusters: int = 4) -> BehaviorClustering:
    global _behavior_model
    if _behavior_model is None:
        _behavior_model = BehaviorClustering(n_clusters=n_clusters)
    return _behavior_model
