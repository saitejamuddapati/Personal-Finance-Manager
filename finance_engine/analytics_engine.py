"""
AI Personal Finance Manager - Analytics Engine

Computes financial analytics, trends, cashflow Sankey flows, and payment rail metrics.
"""

import numpy as np
from datetime import date, timedelta
from typing import List, Dict, Any, Optional
from collections import defaultdict

from database.db_manager import DatabaseManager, get_db_manager
from utils.logger import get_logger

logger = get_logger(__name__)


class AnalyticsEngine:
    """Computes financial analytics and insights strictly isolated per user."""

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        self.db = db_manager or get_db_manager()

    def get_spending_summary(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        totals = self.db.get_total_spending(user_id, start_date, end_date)
        income = float(totals['total_income'])
        spending = float(totals['total_spending'])
        net_flow = income - spending
        savings_rate = (net_flow / income * 100.0) if income > 0 else 0.0
        return {
            'total_spending': round(spending, 2),
            'total_income': round(income, 2),
            'net_flow': round(net_flow, 2),
            'transaction_count': int(totals['transaction_count']),
            'savings_rate': round(savings_rate, 2),
        }

    def get_category_breakdown(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        top_n: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        categories = self.db.get_category_spending(user_id, start_date, end_date)
        total = sum(float(c['total_amount']) for c in categories)
        for cat in categories:
            amt = float(cat['total_amount'])
            cat['total_amount'] = round(amt, 2)
            cat['avg_amount'] = round(float(cat['avg_amount'] or 0), 2)
            cat['percentage'] = round((amt / total * 100.0) if total > 0 else 0.0, 2)
        if top_n:
            categories = categories[:top_n]
        return categories

    def get_monthly_trends(self, user_id: str, months: int = 12) -> List[Dict[str, Any]]:
        rows = self.db.get_monthly_spending(user_id, months)
        return list(reversed(rows))

    def get_spending_trends(
        self,
        user_id: str,
        category: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        months: int = 12,
    ) -> Dict[str, Any]:
        monthly = self.db.get_monthly_spending(user_id, months=months, start_date=start_date, end_date=end_date)
        if not monthly:
            return {
                'trend': 'insufficient_data',
                'monthly_average': 0.0,
                'month_over_month_change': 0.0,
                'data': [],
            }

        oldest_first = list(reversed(monthly))
        spending_values = [float(m['total_spending'] or 0) for m in oldest_first]

        if len(spending_values) >= 2:
            x = np.arange(len(spending_values))
            slope = float(np.polyfit(x, spending_values, 1)[0])
            baseline = float(np.mean(spending_values))
            if baseline > 0 and slope > baseline * 0.05:
                trend = 'increasing'
            elif baseline > 0 and slope < -baseline * 0.05:
                trend = 'decreasing'
            else:
                trend = 'stable'
            prev_val = spending_values[-2]
            mom_change = ((spending_values[-1] - prev_val) / prev_val * 100.0) if prev_val > 0 else 0.0
        else:
            trend = 'insufficient_data'
            mom_change = 0.0

        monthly_avg = float(np.mean(spending_values)) if spending_values else 0.0
        return {
            'trend': trend,
            'monthly_average': round(monthly_avg, 2),
            'month_over_month_change': round(mom_change, 2),
            'data': oldest_first,
        }

    def get_top_expenses(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        transactions = self.db.get_transactions(
            user_id=user_id,
            start_date=start_date,
            end_date=end_date,
            transaction_type='debit',
            include_duplicates=False,
        )
        transactions.sort(key=lambda x: x.amount, reverse=True)
        return [
            {
                'transaction_hash': t.transaction_hash,
                'date': t.date.isoformat(),
                'description': t.description,
                'merchant': t.merchant,
                'category': t.category,
                'payment_rail': t.payment_rail,
                'amount': round(t.amount, 2),
            }
            for t in transactions[:limit]
        ]

    def get_merchant_summary(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        min_transactions: int = 1,
    ) -> List[Dict[str, Any]]:
        transactions = self.db.get_transactions(
            user_id=user_id,
            start_date=start_date,
            end_date=end_date,
            transaction_type='debit',
            include_duplicates=False,
        )
        merchant_data = defaultdict(lambda: {'count': 0, 'total': 0.0, 'category': None})
        for t in transactions:
            key = t.merchant or t.description[:30]
            if key:
                merchant_data[key]['count'] += 1
                merchant_data[key]['total'] += t.amount
                if not merchant_data[key]['category']:
                    merchant_data[key]['category'] = t.category

        results = []
        for merchant, data in merchant_data.items():
            if data['count'] >= min_transactions:
                results.append({
                    'merchant': merchant,
                    'transaction_count': data['count'],
                    'total_spent': round(data['total'], 2),
                    'average_transaction': round(data['total'] / data['count'], 2),
                    'category': data['category'],
                })
        results.sort(key=lambda x: x['total_spent'], reverse=True)
        return results

    def get_payment_rail_breakdown(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> List[Dict[str, Any]]:
        """Breakdown of spending across payment rails (UPI, CARD, NEFT, IMPS, CASH, OTHER)."""
        transactions = self.db.get_transactions(
            user_id=user_id,
            start_date=start_date,
            end_date=end_date,
            transaction_type='debit',
            include_duplicates=False,
        )
        rails = defaultdict(lambda: {'amount': 0.0, 'count': 0})
        total = 0.0
        for t in transactions:
            rail = t.payment_rail or 'OTHER'
            rails[rail]['amount'] += t.amount
            rails[rail]['count'] += 1
            total += t.amount

        out = [
            {
                'rail': rail,
                'total_amount': round(v['amount'], 2),
                'transaction_count': v['count'],
                'percentage': round((v['amount'] / total * 100.0) if total > 0 else 0.0, 2),
            }
            for rail, v in rails.items()
        ]
        out.sort(key=lambda x: x['total_amount'], reverse=True)
        return out

    def get_cashflow_sankey(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """
        Build Income -> Cashflow Pool -> Needs/Wants/Savings -> Categories flow data
        for interactive Cashflow visualization.
        """
        transactions = self.db.get_transactions(
            user_id=user_id,
            start_date=start_date,
            end_date=end_date,
            include_duplicates=False,
        )
        income_sources = defaultdict(float)
        category_spend = defaultdict(float)
        total_income = 0.0
        total_spend = 0.0

        for t in transactions:
            if t.transaction_type == 'credit':
                src = t.merchant or 'Salary & Credits'
                income_sources[src] += t.amount
                total_income += t.amount
            elif t.transaction_type == 'debit':
                cat = t.category or 'Other'
                category_spend[cat] += t.amount
                total_spend += t.amount

        net_savings = max(0.0, total_income - total_spend)
        needs_cats = {'Housing', 'Groceries', 'Bills & Utilities', 'Health & Fitness', 'Transportation', 'Education'}

        needs_total = sum(v for k, v in category_spend.items() if k in needs_cats)
        wants_total = sum(v for k, v in category_spend.items() if k not in needs_cats)

        return {
            'total_income': round(total_income, 2),
            'total_spending': round(total_spend, 2),
            'net_savings': round(net_savings, 2),
            'needs_total': round(needs_total, 2),
            'wants_total': round(wants_total, 2),
            'income_sources': [
                {'name': k, 'amount': round(v, 2)}
                for k, v in sorted(income_sources.items(), key=lambda x: x[1], reverse=True)[:5]
            ],
            'expense_categories': [
                {
                    'category': k,
                    'amount': round(v, 2),
                    'bucket': 'Essentials' if k in needs_cats else 'Discretionary',
                }
                for k, v in sorted(category_spend.items(), key=lambda x: x[1], reverse=True)
            ],
        }

    def compare_periods(
        self,
        user_id: str,
        current_start: Optional[date] = None,
        current_end: Optional[date] = None,
        previous_start: Optional[date] = None,
        previous_end: Optional[date] = None,
    ) -> Dict[str, Any]:
        if current_end is None:
            current_end = date.today()
        if current_start is None:
            current_start = current_end.replace(day=1)
        if previous_end is None:
            previous_end = current_start - timedelta(days=1)
        if previous_start is None:
            previous_start = previous_end.replace(day=1)

        current = self.db.get_total_spending(user_id, current_start, current_end)
        previous = self.db.get_total_spending(user_id, previous_start, previous_end)

        # If calendar current month has no data, fall back to the latest active months in ledger
        if current['transaction_count'] == 0 and previous['transaction_count'] == 0:
            monthly = self.db.get_monthly_spending(user_id, months=2)
            if monthly:
                latest_ym = monthly[0]['month']
                y, m = map(int, latest_ym.split('-'))
                current_start = date(y, m, 1)
                current_end = (date(y + 1, 1, 1) - timedelta(days=1)) if m == 12 else (date(y, m + 1, 1) - timedelta(days=1))
                current = {
                    'total_spending': float(monthly[0]['total_spending'] or 0),
                    'total_income': float(monthly[0]['total_income'] or 0),
                    'transaction_count': int(monthly[0]['transaction_count'] or 0),
                }
                if len(monthly) > 1:
                    py, pm = map(int, monthly[1]['month'].split('-'))
                    previous_start = date(py, pm, 1)
                    previous_end = (date(py + 1, 1, 1) - timedelta(days=1)) if pm == 12 else (date(py, pm + 1, 1) - timedelta(days=1))
                    previous = {
                        'total_spending': float(monthly[1]['total_spending'] or 0),
                        'total_income': float(monthly[1]['total_income'] or 0),
                        'transaction_count': int(monthly[1]['transaction_count'] or 0),
                    }

        spending_change = (
            (current['total_spending'] - previous['total_spending']) / previous['total_spending'] * 100
            if previous['total_spending'] > 0
            else 0
        )
        income_change = (
            (current['total_income'] - previous['total_income']) / previous['total_income'] * 100
            if previous['total_income'] > 0
            else 0
        )
        return {
            'current_period': {
                'start': current_start.isoformat(),
                'end': current_end.isoformat(),
                'spending': round(current['total_spending'], 2),
                'income': round(current['total_income'], 2),
            },
            'previous_period': {
                'start': previous_start.isoformat(),
                'end': previous_end.isoformat(),
                'spending': round(previous['total_spending'], 2),
                'income': round(previous['total_income'], 2),
            },
            'spending_change_pct': round(spending_change, 2),
            'income_change_pct': round(income_change, 2),
        }

    def get_daily_spending_pattern(self, user_id: str, months: int = 6) -> Dict[str, Any]:
        start_date = date.today() - timedelta(days=30 * months)
        transactions = self.db.get_transactions(
            user_id=user_id, start_date=start_date, transaction_type='debit', include_duplicates=False
        )
        if not transactions:
            transactions = self.db.get_transactions(
                user_id=user_id, transaction_type='debit', include_duplicates=False
            )
        dow_spending = defaultdict(list)
        for t in transactions:
            dow_spending[t.date.strftime('%A')].append(t.amount)

        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        pattern = {}
        for day in days:
            amounts = dow_spending.get(day, [])
            pattern[day] = {
                'average': round(float(np.mean(amounts)), 2) if amounts else 0.0,
                'total': round(float(sum(amounts)), 2),
                'count': len(amounts),
            }
        highest_day = max(pattern.items(), key=lambda x: x[1]['average'])
        return {
            'pattern': pattern,
            'highest_spending_day': highest_day[0],
            'highest_average': highest_day[1]['average'],
        }

    def get_income_analysis(self, user_id: str, months: int = 12) -> Dict[str, Any]:
        start_date = date.today() - timedelta(days=30 * months)
        income_txs = self.db.get_transactions(
            user_id=user_id, start_date=start_date, transaction_type='credit', include_duplicates=False
        )
        if not income_txs:
            income_txs = self.db.get_transactions(
                user_id=user_id, transaction_type='credit', include_duplicates=False
            )
        if not income_txs:
            return {'total_income': 0.0, 'average_monthly': 0.0, 'income_sources': [], 'income_stability': 'unknown'}

        monthly_income = defaultdict(float)
        sources = defaultdict(lambda: {'count': 0, 'total': 0.0})
        for t in income_txs:
            monthly_income[t.date.strftime('%Y-%m')] += t.amount
            src = t.merchant or t.description[:30]
            sources[src]['count'] += 1
            sources[src]['total'] += t.amount

        monthly_values = list(monthly_income.values())
        if len(monthly_values) > 1 and np.mean(monthly_values) > 0:
            cv = float(np.std(monthly_values) / np.mean(monthly_values))
            if cv < 0.1:
                stability = 'very_stable'
            elif cv < 0.25:
                stability = 'stable'
            elif cv < 0.5:
                stability = 'variable'
            else:
                stability = 'highly_variable'
        else:
            stability = 'unknown'

        top_sources = sorted(
            [{'source': k, 'count': v['count'], 'total': round(v['total'], 2)} for k, v in sources.items()],
            key=lambda x: x['total'],
            reverse=True,
        )[:5]
        return {
            'total_income': round(sum(monthly_values), 2),
            'average_monthly': round(float(np.mean(monthly_values)), 2),
            'income_stability': stability,
            'income_sources': top_sources,
        }

    def generate_financial_report(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        if start_date is None and end_date is None:
            all_txs = self.db.get_transactions(user_id=user_id, include_duplicates=False, limit=None)
            if all_txs:
                start_date = min(t.date for t in all_txs)
                end_date = max(t.date for t in all_txs)
            else:
                end_date = date.today()
                start_date = end_date - timedelta(days=90)
        else:
            if end_date is None:
                end_date = date.today()
            if start_date is None:
                start_date = end_date - timedelta(days=90)
        return {
            'period': {'start': start_date.isoformat(), 'end': end_date.isoformat()},
            'summary': self.get_spending_summary(user_id, start_date, end_date),
            'category_breakdown': self.get_category_breakdown(user_id, start_date, end_date),
            'top_expenses': self.get_top_expenses(user_id, start_date, end_date),
            'monthly_trends': self.get_monthly_trends(user_id, 6),
            'merchant_summary': self.get_merchant_summary(user_id, start_date, end_date),
            'payment_rails': self.get_payment_rail_breakdown(user_id, start_date, end_date),
            'cashflow_sankey': self.get_cashflow_sankey(user_id, start_date, end_date),
            'daily_pattern': self.get_daily_spending_pattern(user_id),
            'income_analysis': self.get_income_analysis(user_id),
        }
