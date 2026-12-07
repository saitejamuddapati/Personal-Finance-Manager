"""
AI Personal Finance Manager - Subscription Detector

Detects recurring payments & subscriptions (including Indian & global SaaS/OTT/UPI autopay).
"""

import uuid
from datetime import date, timedelta
from typing import List, Dict, Any, Optional
from collections import defaultdict
import numpy as np

from database.db_manager import DatabaseManager, get_db_manager
from database.models import Subscription
from utils.logger import get_logger

logger = get_logger(__name__)


class SubscriptionDetector:
    """Detects and manages recurring payments and subscriptions."""

    KNOWN_SUBSCRIPTIONS = {
        'netflix': 'monthly',
        'spotify': 'monthly',
        'hulu': 'monthly',
        'disney+': 'monthly',
        'disney+ hotstar': 'monthly',
        'hotstar': 'monthly',
        'jiocinema': 'monthly',
        'sonyliv': 'monthly',
        'zee5': 'monthly',
        'hbo max': 'monthly',
        'amazon prime': 'monthly',
        'youtube premium': 'monthly',
        'apple music': 'monthly',
        'apple tv': 'monthly',
        'adobe': 'monthly',
        'microsoft': 'monthly',
        'google one': 'monthly',
        'dropbox': 'monthly',
        'icloud': 'monthly',
        'github': 'monthly',
        'notion': 'monthly',
        'slack': 'monthly',
        'zoom': 'monthly',
        'canva': 'monthly',
        'chatgpt': 'monthly',
        'openai': 'monthly',
        'claude': 'monthly',
        'cult.fit': 'monthly',
        'planet fitness': 'monthly',
        'gym': 'monthly',
        'internet bill': 'monthly',
        'airtel': 'monthly',
        'jio': 'monthly',
        'swiggy one': 'monthly',
        'zomato gold': 'monthly',
        'audible': 'monthly',
    }

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        self.db = db_manager or get_db_manager()

    def detect_subscriptions(
        self,
        user_id: str,
        lookback_months: int = 12,
        min_occurrences: int = 2,
        max_variance_pct: float = 0.15,
    ) -> List[Dict[str, Any]]:
        end_date = date.today()
        start_date = end_date - timedelta(days=30 * lookback_months)

        transactions = self.db.get_transactions(
            user_id=user_id,
            start_date=start_date,
            transaction_type='debit',
            include_duplicates=False,
        )
        if len(transactions) < 2:
            transactions = self.db.get_transactions(
                user_id=user_id,
                transaction_type='debit',
                include_duplicates=False,
            )

        if len(transactions) < min_occurrences:
            return []

        merchant_transactions = defaultdict(list)
        for t in transactions:
            key = (t.merchant or t.description[:30]).strip().lower()
            if key:
                merchant_transactions[key].append(t)

        detected_subs = []
        for merchant_lower, txs in merchant_transactions.items():
            if len(txs) < min_occurrences:
                continue

            txs.sort(key=lambda x: x.date)
            is_known = any(known in merchant_lower for known in self.KNOWN_SUBSCRIPTIONS)

            skip_categories = ['food', 'groceries', 'dining', 'restaurant', 'shopping', 'transportation', 'gas']
            tx_category = (txs[0].category or '').lower()
            if not is_known and any(skip in tx_category for skip in skip_categories):
                continue

            amounts = [t.amount for t in txs]
            avg_amount = float(np.mean(amounts))
            variance = ((max(amounts) - min(amounts)) / avg_amount) if avg_amount > 0 else 0.0
            if variance > max_variance_pct and not is_known:
                continue

            intervals = [(txs[i].date - txs[i - 1].date).days for i in range(1, len(txs))]
            if not intervals:
                continue

            avg_interval = float(np.mean(intervals))
            std_interval = float(np.std(intervals))
            frequency = self._determine_frequency(avg_interval, is_known, merchant_lower)
            if not frequency:
                continue

            confidence_factors = []
            if len(txs) >= 4:
                confidence_factors.append(0.3)
            elif len(txs) >= 2:
                confidence_factors.append(0.15)
            if variance < 0.05:
                confidence_factors.append(0.3)
            elif variance < max_variance_pct:
                confidence_factors.append(0.15)
            if is_known:
                confidence_factors.append(0.3)
            if avg_interval > 0 and std_interval / avg_interval < 0.25:
                confidence_factors.append(0.1)

            confidence = min(sum(confidence_factors), 1.0)
            last_charged = txs[-1].date
            next_expected = self._predict_next_charge(last_charged, frequency)

            detected_subs.append({
                'merchant': txs[0].merchant or txs[0].description[:30],
                'amount': round(avg_amount, 2),
                'currency': txs[0].currency,
                'frequency': frequency,
                'occurrences': len(txs),
                'first_charged': txs[0].date.isoformat(),
                'last_charged': last_charged.isoformat(),
                'next_expected': next_expected.isoformat() if next_expected else None,
                'confidence': round(confidence, 2),
                'amount_variance': round(variance, 3),
                'category': txs[0].category or 'Subscriptions',
                'is_known_subscription': is_known,
            })

        detected_subs.sort(key=lambda x: x['confidence'], reverse=True)
        return detected_subs

    def _determine_frequency(self, avg_interval: float, is_known: bool, merchant: str) -> Optional[str]:
        if is_known:
            for known, freq in self.KNOWN_SUBSCRIPTIONS.items():
                if known in merchant:
                    return freq
        if 5 <= avg_interval <= 9:
            return 'weekly'
        elif 12 <= avg_interval <= 17:
            return 'bi_weekly'
        elif 25 <= avg_interval <= 35:
            return 'monthly'
        elif 55 <= avg_interval <= 65:
            return 'bi_monthly'
        elif 85 <= avg_interval <= 96:
            return 'quarterly'
        elif 350 <= avg_interval <= 380:
            return 'yearly'
        return None

    def _predict_next_charge(self, last_charged: date, frequency: str) -> Optional[date]:
        days_map = {
            'weekly': 7, 'bi_weekly': 14, 'monthly': 30,
            'bi_monthly': 60, 'quarterly': 90, 'yearly': 365,
        }
        days = days_map.get(frequency)
        return (last_charged + timedelta(days=days)) if days else None

    def save_subscriptions(self, user_id: str, subscriptions: List[Dict[str, Any]]) -> int:
        existing = self.db.get_subscriptions(user_id)
        existing_merchants = {e.merchant.lower() for e in existing}
        saved = 0
        for sub_data in subscriptions:
            if sub_data['merchant'].lower() in existing_merchants:
                continue
            subscription = Subscription(
                sub_id=str(uuid.uuid4()),
                user_id=user_id,
                merchant=sub_data['merchant'],
                amount=sub_data['amount'],
                currency=sub_data.get('currency', 'INR'),
                frequency=sub_data['frequency'],
                last_charged=date.fromisoformat(sub_data['last_charged']),
                next_expected=date.fromisoformat(sub_data['next_expected']) if sub_data.get('next_expected') else None,
                confidence=sub_data['confidence'],
                status='active',
                category=sub_data.get('category', 'Subscriptions'),
                auto_detected=True,
            )
            if self.db.insert_subscription(subscription):
                existing_merchants.add(sub_data['merchant'].lower())
                saved += 1
        return saved

    def add_manual_subscription(
        self,
        user_id: str,
        merchant: str,
        amount: float,
        frequency: str = "monthly",
        last_charged: Optional[date] = None,
        currency: str = "INR",
        category: str = "Subscriptions",
    ) -> Subscription:
        last_d = last_charged or date.today()
        next_d = self._predict_next_charge(last_d, frequency)
        sub = Subscription(
            sub_id=str(uuid.uuid4()),
            user_id=user_id,
            merchant=merchant.strip(),
            amount=float(amount),
            currency=currency,
            frequency=frequency,
            last_charged=last_d,
            next_expected=next_d,
            confidence=1.0,
            status='active',
            category=category,
            auto_detected=False,
        )
        self.db.insert_subscription(sub)
        return sub

    def get_subscriptions(self, user_id: str, status: Optional[str] = None) -> List[Subscription]:
        return self.db.get_subscriptions(user_id, status)

    def update_subscription_status(self, sub_id: str, user_id: str, status: str) -> bool:
        return self.db.update_subscription_status(sub_id, user_id, status)

    def delete_subscription(self, sub_id: str, user_id: str) -> bool:
        return self.db.delete_subscription(sub_id, user_id)

    def get_upcoming_charges(self, user_id: str, days: int = 30) -> List[Dict[str, Any]]:
        subscriptions = self.get_subscriptions(user_id, 'active')
        upcoming = []
        today = date.today()
        cutoff = today + timedelta(days=days)
        for sub in subscriptions:
            if not sub.next_expected:
                continue
            # Roll forward next_expected if last statement was historical so user sees upcoming cycle
            nxt = sub.next_expected
            step = {'weekly': 7, 'bi_weekly': 14, 'monthly': 30, 'bi_monthly': 60, 'quarterly': 90, 'yearly': 365}.get(sub.frequency, 30)
            while nxt < today:
                nxt = nxt + timedelta(days=step)
            if today <= nxt <= cutoff:
                upcoming.append({
                    'sub_id': sub.sub_id,
                    'merchant': sub.merchant,
                    'amount': round(sub.amount, 2),
                    'currency': sub.currency,
                    'frequency': sub.frequency,
                    'next_charge': nxt.isoformat(),
                    'days_until': (nxt - today).days,
                })
        upcoming.sort(key=lambda x: x['days_until'])
        return upcoming

    def get_subscription_summary(self, user_id: str) -> Dict[str, Any]:
        subscriptions = self.get_subscriptions(user_id)
        active = [s for s in subscriptions if s.status == 'active']
        monthly_total = 0.0
        yearly_total = 0.0
        for sub in active:
            if sub.frequency == 'weekly':
                monthly_total += sub.amount * 4.33
                yearly_total += sub.amount * 52
            elif sub.frequency == 'bi_weekly':
                monthly_total += sub.amount * 2.17
                yearly_total += sub.amount * 26
            elif sub.frequency == 'monthly':
                monthly_total += sub.amount
                yearly_total += sub.amount * 12
            elif sub.frequency == 'bi_monthly':
                monthly_total += sub.amount / 2
                yearly_total += sub.amount * 6
            elif sub.frequency == 'quarterly':
                monthly_total += sub.amount / 3
                yearly_total += sub.amount * 4
            elif sub.frequency == 'yearly':
                monthly_total += sub.amount / 12
                yearly_total += sub.amount

        return {
            'total_monthly': round(monthly_total, 2),
            'total_yearly': round(yearly_total, 2),
            'subscription_count': len(active),
            'all_count': len(subscriptions),
            'subscriptions': [sub.to_dict() for sub in subscriptions],
            'upcoming_charges': self.get_upcoming_charges(user_id, 30),
        }

    def analyze_subscription_spending(self, user_id: str) -> Dict[str, Any]:
        summary = self.get_subscription_summary(user_id)
        from .analytics_engine import AnalyticsEngine
        analytics = AnalyticsEngine(self.db)
        total_spending = analytics.get_spending_summary(user_id)
        subscription_pct = (
            (summary['total_yearly'] / total_spending['total_spending'] * 100.0)
            if total_spending['total_spending'] > 0
            else 0.0
        )
        categories = defaultdict(float)
        for sub in summary.get('subscriptions', []):
            if sub.get('status') == 'active':
                categories[sub.get('category', 'Subscriptions')] += sub['amount']
        top_categories = sorted(
            [{'category': k, 'monthly_amount': round(v, 2)} for k, v in categories.items()],
            key=lambda x: x['monthly_amount'],
            reverse=True,
        )[:5]
        return {
            'total_monthly': summary['total_monthly'],
            'monthly_subscription_cost': summary['total_monthly'],
            'yearly_subscription_cost': summary['total_yearly'],
            'pct_of_total_spending': round(subscription_pct, 2),
            'subscription_count': summary['subscription_count'],
            'top_subscription_categories': top_categories,
            'upcoming_charges_30d': len(summary.get('upcoming_charges', [])),
        }
