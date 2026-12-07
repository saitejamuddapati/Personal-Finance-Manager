"""
AI Personal Finance Manager - Anomaly Detector

Combines statistical Z-score, frequency/merchant/category anomaly detection
with Isolation Forest ML scoring — strictly on debit spending transactions.
"""

import numpy as np
from datetime import date, timedelta
from typing import List, Dict, Any, Optional
from collections import defaultdict

from database.db_manager import DatabaseManager, get_db_manager
from ml_models.anomaly_model import AnomalyDetectionModel
from utils.normalizer import DataNormalizer
from utils.logger import get_logger

logger = get_logger(__name__)


class AnomalyDetector:
    """Detects anomalies in financial transactions."""

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        self.db = db_manager or get_db_manager()

    def _get_debit_history(self, user_id: str, lookback_months: int = 12):
        end_date = date.today()
        start_date = end_date - timedelta(days=30 * lookback_months)
        txs = self.db.get_transactions(
            user_id=user_id,
            start_date=start_date,
            transaction_type='debit',
            include_duplicates=False,
        )
        # If user's uploaded statements are older than lookback_months, fall back to all debits
        if len(txs) < 5:
            txs = self.db.get_transactions(
                user_id=user_id,
                transaction_type='debit',
                include_duplicates=False,
            )
        return txs

    def detect_amount_anomalies(
        self,
        user_id: str,
        lookback_months: int = 12,
        threshold_std: float = 1.5,
    ) -> List[Dict[str, Any]]:
        transactions = self._get_debit_history(user_id, lookback_months)
        if len(transactions) < 5:
            return []

        category_amounts = defaultdict(list)
        for t in transactions:
            category_amounts[t.category or 'Other'].append(t.amount)

        global_amounts = [t.amount for t in transactions]
        global_mean = float(np.mean(global_amounts)) if global_amounts else 0.0
        global_std = float(np.std(global_amounts)) if len(global_amounts) > 1 else 1.0
        if global_std == 0:
            global_std = 1.0

        category_stats = {}
        for cat, amounts in category_amounts.items():
            if len(amounts) >= 3 and np.std(amounts) > 0:
                category_stats[cat] = {'mean': float(np.mean(amounts)), 'std': float(np.std(amounts))}
            else:
                category_stats[cat] = {'mean': global_mean, 'std': global_std}

        anomalies = []
        for t in transactions:
            cat = t.category or 'Other'
            stats = category_stats.get(cat, {'mean': global_mean, 'std': global_std})
            std_val = stats['std'] if stats['std'] > 0 else 1.0
            z_score = (t.amount - stats['mean']) / std_val
            if z_score > threshold_std:
                sym = DataNormalizer.get_currency_symbol(t.currency)
                anomalies.append({
                    'type': 'unusual_amount',
                    'severity': 'high' if z_score > threshold_std * 1.4 else 'medium',
                    'transaction': {
                        'hash': t.transaction_hash,
                        'date': t.date.isoformat(),
                        'description': t.description,
                        'merchant': t.merchant,
                        'category': t.category,
                        'amount': round(t.amount, 2),
                        'currency': t.currency,
                    },
                    'category_average': round(stats['mean'], 2),
                    'z_score': round(float(z_score), 2),
                    'message': (
                        f"Unusually large {cat} charge: {sym}{t.amount:,.2f} "
                        f"at {t.merchant or t.description} (usual avg {sym}{stats['mean']:,.2f})"
                    ),
                })

        anomalies.sort(key=lambda x: x['z_score'], reverse=True)
        return anomalies

    def detect_ml_anomalies(self, user_id: str) -> List[Dict[str, Any]]:
        """Run Isolation Forest unsupervised anomaly model on user's debit ledger."""
        transactions = self._get_debit_history(user_id, 12)
        if len(transactions) < 10:
            return []

        tx_dicts = [t.to_dict() for t in transactions]
        model = AnomalyDetectionModel(contamination=0.08)
        model.fit(tx_dicts)
        ml_hits = model.detect_anomalies(tx_dicts)

        results = []
        for hit in ml_hits[:5]:
            tx = hit['transaction']
            sym = DataNormalizer.get_currency_symbol(tx.get('currency', 'INR'))
            results.append({
                'type': 'ml_isolation_forest',
                'severity': 'high' if hit['confidence'] >= 0.8 else 'medium',
                'transaction': {
                    'hash': tx.get('transaction_hash'),
                    'date': tx.get('date'),
                    'description': tx.get('description'),
                    'merchant': tx.get('merchant'),
                    'category': tx.get('category'),
                    'amount': tx.get('amount'),
                    'currency': tx.get('currency', 'INR'),
                },
                'anomaly_score': hit['anomaly_score'],
                'confidence': hit['confidence'],
                'message': f"Unusual spending pattern: {tx.get('description')} ({sym}{float(tx.get('amount', 0)):,.2f})",
            })
        return results

    def detect_frequency_anomalies(self, user_id: str, lookback_months: int = 6) -> List[Dict[str, Any]]:
        transactions = self._get_debit_history(user_id, lookback_months)
        if len(transactions) < 10:
            return []

        merchant_transactions = defaultdict(list)
        for t in transactions:
            if t.merchant:
                merchant_transactions[t.merchant].append(t)

        anomalies = []
        for merchant, txs in merchant_transactions.items():
            if len(txs) < 3:
                continue
            txs.sort(key=lambda x: x.date)
            intervals = [(txs[i].date - txs[i - 1].date).days for i in range(1, len(txs))]
            if not intervals:
                continue
            avg_interval = float(np.mean(intervals))
            std_interval = float(np.std(intervals))
            recent_intervals = intervals[-3:]
            recent_avg = float(np.mean(recent_intervals))

            if std_interval > 0 and recent_avg < avg_interval - 2 * std_interval:
                anomalies.append({
                    'type': 'increased_frequency',
                    'severity': 'medium',
                    'merchant': merchant,
                    'category': txs[0].category,
                    'typical_interval_days': round(avg_interval, 1),
                    'recent_interval_days': round(recent_avg, 1),
                    'transaction_count': len(txs),
                    'message': f"Increased frequency at {merchant}: every {recent_avg:.0f} days vs typical {avg_interval:.0f} days",
                })
            if sum(1 for i in recent_intervals if i <= 1) >= 2:
                anomalies.append({
                    'type': 'burst_spending',
                    'severity': 'medium',
                    'merchant': merchant,
                    'category': txs[0].category,
                    'message': f"Burst spending detected at {merchant} (multiple rapid charges)",
                })
        return anomalies

    def detect_merchant_anomalies(self, user_id: str, lookback_months: int = 6) -> List[Dict[str, Any]]:
        all_transactions = self._get_debit_history(user_id, lookback_months)
        if len(all_transactions) < 15:
            return []

        latest_date = max(t.date for t in all_transactions)
        recent_cutoff = latest_date - timedelta(days=14)
        historical_merchants = {t.merchant.lower() for t in all_transactions if t.date < recent_cutoff and t.merchant}
        recent_transactions = [t for t in all_transactions if t.date >= recent_cutoff]

        anomalies = []
        seen = set()
        for t in recent_transactions:
            if not t.merchant:
                continue
            ml = t.merchant.lower()
            if ml in seen:
                continue
            if ml not in historical_merchants and t.amount >= 1000:
                seen.add(ml)
                sym = DataNormalizer.get_currency_symbol(t.currency)
                anomalies.append({
                    'type': 'new_merchant',
                    'severity': 'low',
                    'transaction': {
                        'hash': t.transaction_hash,
                        'date': t.date.isoformat(),
                        'description': t.description,
                        'merchant': t.merchant,
                        'category': t.category,
                        'amount': round(t.amount, 2),
                        'currency': t.currency,
                    },
                    'message': f"New high-value merchant: {t.merchant} ({sym}{t.amount:,.2f})",
                })
        return anomalies

    def detect_category_anomalies(self, user_id: str, lookback_months: int = 6) -> List[Dict[str, Any]]:
        transactions = self._get_debit_history(user_id, lookback_months)
        if len(transactions) < 15:
            return []

        monthly_cat = defaultdict(lambda: defaultdict(float))
        for t in transactions:
            monthly_cat[t.date.strftime('%Y-%m')][t.category or 'Other'] += t.amount
        if len(monthly_cat) < 2:
            return []

        latest_month = max(monthly_cat.keys())
        cat_values = defaultdict(list)
        for m_data in monthly_cat.values():
            for cat, amt in m_data.items():
                cat_values[cat].append(amt)

        anomalies = []
        for cat, amt in monthly_cat[latest_month].items():
            vals = cat_values[cat]
            if len(vals) >= 2 and np.std(vals) > 0:
                mean_v = float(np.mean(vals))
                z = (amt - mean_v) / float(np.std(vals))
                if z > 1.5:
                    anomalies.append({
                        'type': 'category_increased',
                        'severity': 'high' if z > 2.2 else 'medium',
                        'category': cat,
                        'current_amount': round(amt, 2),
                        'typical_amount': round(mean_v, 2),
                        'z_score': round(float(z), 2),
                        'message': f"Higher spending in {cat} during {latest_month}: ₹{amt:,.2f} vs ₹{mean_v:,.2f} monthly avg",
                    })
        return anomalies

    def detect_all_anomalies(self, user_id: str) -> Dict[str, Any]:
        amount_anomalies = self.detect_amount_anomalies(user_id)
        frequency_anomalies = self.detect_frequency_anomalies(user_id)
        merchant_anomalies = self.detect_merchant_anomalies(user_id)
        category_anomalies = self.detect_category_anomalies(user_id)
        ml_anomalies = self.detect_ml_anomalies(user_id)

        # Deduplicate ML hits that already appeared in amount_anomalies
        seen_hashes = {a['transaction']['hash'] for a in amount_anomalies if 'transaction' in a}
        unique_ml = [m for m in ml_anomalies if m['transaction'].get('hash') not in seen_hashes]

        all_anomalies = amount_anomalies + unique_ml + frequency_anomalies + merchant_anomalies + category_anomalies
        severity_order = {'high': 0, 'medium': 1, 'low': 2}
        all_anomalies.sort(key=lambda x: severity_order.get(x.get('severity', 'low'), 3))

        return {
            'amount_anomalies': amount_anomalies,
            'ml_anomalies': unique_ml,
            'frequency_anomalies': frequency_anomalies,
            'merchant_anomalies': merchant_anomalies,
            'category_anomalies': category_anomalies,
            'all_anomalies': all_anomalies,
            'total_count': len(all_anomalies),
            'high_severity_count': sum(1 for a in all_anomalies if a.get('severity') == 'high'),
        }

    def get_anomaly_summary(self, user_id: str) -> Dict[str, Any]:
        results = self.detect_all_anomalies(user_id)
        return {
            'total_anomalies': results['total_count'],
            'high_severity': results['high_severity_count'],
            'recent_anomalies': results['all_anomalies'][:10],
            'has_anomalies': results['total_count'] > 0,
        }
