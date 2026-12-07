"""
AI Personal Finance Manager - Database Models
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime, date
from typing import Optional, Dict, Any
import json


@dataclass
class User:
    """User representation for authentication"""
    user_id: str
    username: str
    password_hash: str
    salt: str
    email: Optional[str] = None
    full_name: Optional[str] = None
    password_iterations: int = 600000
    role: str = "user"
    token_version: int = 1
    failed_attempts: int = 0
    locked_until: Optional[datetime] = None
    last_login: Optional[datetime] = None
    preferred_currency: str = "INR"
    created_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary safely excluding secrets"""
        data = asdict(self)
        for key in ('created_at', 'locked_until', 'last_login'):
            if isinstance(data.get(key), datetime):
                data[key] = data[key].isoformat()
        data.pop('password_hash', None)
        data.pop('salt', None)
        data.pop('password_iterations', None)
        return data


@dataclass
class Transaction:
    """Transaction model with full data lineage and payment rail metadata"""
    transaction_hash: str
    upload_id: str
    file_hash: str
    row_number: int
    date: date
    description: str
    amount: float
    user_id: Optional[str] = None
    currency: str = "INR"
    transaction_type: str = "debit"
    category: Optional[str] = None
    merchant: Optional[str] = None
    category_confidence: Optional[float] = None
    source_type: str = "csv_upload"
    account_id: Optional[str] = None
    payment_rail: str = "OTHER"
    upi_vpa: Optional[str] = None
    external_tx_id: Optional[str] = None
    notes: Optional[str] = None
    duplicate_flag: bool = False
    similarity_score: Optional[float] = None
    duplicate_group_id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        if isinstance(data.get('date'), date):
            data['date'] = data['date'].isoformat()
        if isinstance(data.get('created_at'), datetime):
            data['created_at'] = data['created_at'].isoformat()
        if isinstance(data.get('updated_at'), datetime):
            data['updated_at'] = data['updated_at'].isoformat()
        return data

    @classmethod
    def from_row(cls, row: Any) -> 'Transaction':
        """Create from sqlite3.Row or tuple safely by column names when available"""
        if hasattr(row, 'keys'):
            keys = set(row.keys())
            d_val = row['date']
            parsed_date = (
                datetime.strptime(d_val[:10], '%Y-%m-%d').date()
                if isinstance(d_val, str)
                else d_val
            )
            return cls(
                transaction_hash=row['transaction_hash'],
                upload_id=row['upload_id'],
                file_hash=row['file_hash'],
                user_id=row['user_id'] if 'user_id' in keys else None,
                row_number=row['row_number'],
                date=parsed_date,
                description=row['description'],
                amount=float(row['amount']),
                currency=row['currency'] or 'INR',
                transaction_type=row['transaction_type'] or 'debit',
                category=row['category'],
                merchant=row['merchant'],
                category_confidence=float(row['category_confidence']) if row['category_confidence'] is not None else None,
                source_type=row['source_type'] if 'source_type' in keys and row['source_type'] else 'csv_upload',
                account_id=row['account_id'] if 'account_id' in keys else None,
                payment_rail=row['payment_rail'] if 'payment_rail' in keys and row['payment_rail'] else 'OTHER',
                upi_vpa=row['upi_vpa'] if 'upi_vpa' in keys else None,
                external_tx_id=row['external_tx_id'] if 'external_tx_id' in keys else None,
                notes=row['notes'] if 'notes' in keys else None,
                duplicate_flag=bool(row['duplicate_flag']),
                similarity_score=float(row['similarity_score']) if row['similarity_score'] is not None else None,
                duplicate_group_id=row['duplicate_group_id'],
                created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else None,
                updated_at=datetime.fromisoformat(row['updated_at']) if row['updated_at'] else None,
            )

        return cls(
            transaction_hash=row[0],
            upload_id=row[1],
            file_hash=row[2],
            row_number=row[3],
            date=datetime.strptime(row[4], '%Y-%m-%d').date() if isinstance(row[4], str) else row[4],
            description=row[5],
            amount=float(row[6]),
            currency=row[7] if len(row) > 7 else "INR",
            transaction_type=row[8] if len(row) > 8 else "debit",
            category=row[9] if len(row) > 9 else None,
            merchant=row[10] if len(row) > 10 else None,
            category_confidence=float(row[11]) if len(row) > 11 and row[11] else None,
            duplicate_flag=bool(row[12]) if len(row) > 12 else False,
            similarity_score=float(row[13]) if len(row) > 13 and row[13] else None,
            duplicate_group_id=row[14] if len(row) > 14 else None,
            created_at=datetime.fromisoformat(row[15]) if len(row) > 15 and row[15] else None,
            updated_at=datetime.fromisoformat(row[16]) if len(row) > 16 and row[16] else None,
        )


@dataclass
class File:
    """File metadata model"""
    file_hash: str
    filename: str
    file_size: int
    mime_type: str
    processed_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        for k in ('processed_at', 'created_at'):
            if isinstance(data.get(k), datetime):
                data[k] = data[k].isoformat()
        return data


@dataclass
class Upload:
    """Upload session model"""
    upload_id: str
    file_hash: str
    user_id: str
    uploaded_at: Optional[datetime] = None
    status: str = "pending"
    error_message: Optional[str] = None
    record_count: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        if isinstance(data.get('uploaded_at'), datetime):
            data['uploaded_at'] = data['uploaded_at'].isoformat()
        return data


@dataclass
class Budget:
    """Budget model"""
    budget_id: str
    user_id: str
    category: str
    amount: float
    currency: str = "INR"
    period: str = "monthly"
    start_date: date = field(default_factory=date.today)
    end_date: Optional[date] = None
    alert_threshold: float = 0.8
    is_active: bool = True
    notes: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        for k in ('start_date', 'end_date'):
            if isinstance(data.get(k), date):
                data[k] = data[k].isoformat()
        for k in ('created_at', 'updated_at'):
            if isinstance(data.get(k), datetime):
                data[k] = data[k].isoformat()
        return data


@dataclass
class Subscription:
    """Subscription model"""
    sub_id: str
    user_id: str
    merchant: str
    amount: float
    currency: str = "INR"
    frequency: str = "monthly"
    last_charged: date = field(default_factory=date.today)
    next_expected: Optional[date] = None
    confidence: float = 0.0
    status: str = "active"
    category: str = "Subscriptions"
    auto_detected: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        for k in ('last_charged', 'next_expected'):
            if isinstance(data.get(k), date):
                data[k] = data[k].isoformat()
        for k in ('created_at', 'updated_at'):
            if isinstance(data.get(k), datetime):
                data[k] = data[k].isoformat()
        return data


@dataclass
class SavingsGoal:
    """Financial savings goal model"""
    goal_id: str
    user_id: str
    name: str
    target_amount: float
    current_amount: float = 0.0
    monthly_contribution: float = 0.0
    category: str = "Savings"
    currency: str = "INR"
    target_date: Optional[date] = None
    priority: str = "medium"
    status: str = "active"
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        if isinstance(data.get('target_date'), date):
            data['target_date'] = data['target_date'].isoformat()
        for k in ('created_at', 'updated_at'):
            if isinstance(data.get(k), datetime):
                data[k] = data[k].isoformat()
        progress_pct = (self.current_amount / self.target_amount * 100) if self.target_amount > 0 else 0.0
        data['progress_pct'] = round(min(progress_pct, 100.0), 2)
        return data


@dataclass
class LinkedAccount:
    """Bank account, UPI VPA, card, investment, or loan account"""
    account_id: str
    user_id: str
    account_name: str
    account_type: str
    institution: Optional[str] = None
    masked_number: Optional[str] = None
    upi_vpa: Optional[str] = None
    currency: str = "INR"
    balance: float = 0.0
    is_active: bool = True
    last_synced_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        for k in ('last_synced_at', 'created_at', 'updated_at'):
            if isinstance(data.get(k), datetime):
                data[k] = data[k].isoformat()
        return data


@dataclass
class FinancialMetric:
    metric_id: str
    user_id: str
    metric_type: str
    metric_value: float
    currency: Optional[str] = None
    period: Optional[str] = None
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    calculated_at: Optional[datetime] = None
    metadata: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        for k in ('period_start', 'period_end'):
            if isinstance(data.get(k), date):
                data[k] = data[k].isoformat()
        if isinstance(data.get('calculated_at'), datetime):
            data['calculated_at'] = data['calculated_at'].isoformat()
        if data.get('metadata'):
            data['metadata'] = json.dumps(data['metadata'])
        return data


@dataclass
class ChatMessage:
    message_id: str
    user_id: str
    session_id: str
    role: str
    content: str
    timestamp: Optional[datetime] = None
    context: Optional[Dict[str, Any]] = None
    intent: Optional[str] = None
    confidence: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        if isinstance(data.get('timestamp'), datetime):
            data['timestamp'] = data['timestamp'].isoformat()
        return data


@dataclass
class AuditLog:
    log_id: str
    event_type: str
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None
    user_id: Optional[str] = None
    timestamp: Optional[datetime] = None
    details: Optional[Dict[str, Any]] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        if isinstance(data.get('timestamp'), datetime):
            data['timestamp'] = data['timestamp'].isoformat()
        return data


@dataclass
class Preference:
    pref_id: str
    user_id: str
    pref_key: str
    pref_value: Optional[str] = None
    updated_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        if isinstance(data.get('updated_at'), datetime):
            data['updated_at'] = data['updated_at'].isoformat()
        return data


@dataclass
class TransactionVersion:
    version_id: str
    transaction_hash: str
    version_number: int
    category: Optional[str] = None
    description: Optional[str] = None
    amount: Optional[float] = None
    updated_at: Optional[datetime] = None
    updated_by: Optional[str] = None
    change_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        if isinstance(data.get('updated_at'), datetime):
            data['updated_at'] = data['updated_at'].isoformat()
        return data
