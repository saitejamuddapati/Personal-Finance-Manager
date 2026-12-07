"""
AI Personal Finance Manager - Net Worth & Linked Accounts Engine
"""

import json
import uuid
from datetime import date, datetime
from typing import Dict, Any, List, Optional

from database.db_manager import DatabaseManager, get_db_manager

ASSET_TYPES = {'bank', 'upi', 'wallet', 'investment', 'cash'}
LIABILITY_TYPES = {'loan', 'credit_card'}


class NetWorthEngine:
    """Computes net worth from linked bank/UPI/investment/loan accounts and cashflow."""

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        self.db = db_manager or get_db_manager()

    def get_net_worth_summary(self, user_id: str) -> Dict[str, Any]:
        accounts = self.db.get_linked_accounts(user_id)
        total_assets = sum(a.balance for a in accounts if a.account_type in ASSET_TYPES and a.is_active)
        total_liabilities = sum(abs(a.balance) for a in accounts if a.account_type in LIABILITY_TYPES and a.is_active)
        net_worth = total_assets - total_liabilities

        breakdown = {}
        for a in accounts:
            if not a.is_active:
                continue
            breakdown[a.account_type] = round(breakdown.get(a.account_type, 0.0) + a.balance, 2)

        return {
            'total_assets': round(total_assets, 2),
            'total_liabilities': round(total_liabilities, 2),
            'net_worth': round(net_worth, 2),
            'account_count': len(accounts),
            'breakdown': breakdown,
            'accounts': [a.to_dict() for a in accounts],
            'history': self.get_snapshot_history(user_id),
        }

    def record_snapshot(self, user_id: str) -> Dict[str, Any]:
        accounts = self.db.get_linked_accounts(user_id)
        total_assets = sum(a.balance for a in accounts if a.account_type in ASSET_TYPES and a.is_active)
        total_liabilities = sum(abs(a.balance) for a in accounts if a.account_type in LIABILITY_TYPES and a.is_active)
        net_worth = total_assets - total_liabilities
        breakdown = {
            a.account_type: round(sum(x.balance for x in accounts if x.account_type == a.account_type and x.is_active), 2)
            for a in accounts
        }
        snapshot_id = str(uuid.uuid4())
        today_str = date.today().isoformat()
        with self.db.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO net_worth_snapshots (
                    snapshot_id, user_id, snapshot_date, total_assets, total_liabilities, net_worth, breakdown_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot_id, user_id, today_str,
                    round(total_assets, 2), round(total_liabilities, 2), round(net_worth, 2),
                    json.dumps(breakdown), datetime.utcnow().isoformat(),
                ),
            )
            conn.commit()
        return {
            'snapshot_id': snapshot_id,
            'snapshot_date': today_str,
            'total_assets': round(total_assets, 2),
            'total_liabilities': round(total_liabilities, 2),
            'net_worth': round(net_worth, 2),
        }

    def get_snapshot_history(self, user_id: str, limit: int = 24) -> List[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT snapshot_date, total_assets, total_liabilities, net_worth
                FROM net_worth_snapshots
                WHERE user_id = ?
                ORDER BY snapshot_date ASC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]
