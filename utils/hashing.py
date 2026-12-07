"""
AI Personal Finance Manager - Hashing Utilities

Provides SHA256 hashing for data integrity, deduplication, and multi-tenant isolation.
"""

import hashlib
import re
from datetime import date
from typing import Union, Optional


class HashGenerator:
    """SHA256 hash generator for financial data integrity"""

    @staticmethod
    def hash_file_content(content: Union[bytes, str]) -> str:
        if isinstance(content, str):
            content = content.encode('utf-8')
        return hashlib.sha256(content).hexdigest()

    @staticmethod
    def hash_transaction(
        date_val: Union[date, str],
        description: str,
        amount: float,
        file_hash: str,
        row_number: int,
        user_id: Optional[str] = None,
    ) -> str:
        """
        Generate SHA256 hash for a transaction.
        Includes user_id when provided so different tenants uploading identical
        files never collide on primary keys.
        """
        if isinstance(date_val, date):
            date_str = date_val.isoformat()
        else:
            date_str = str(date_val)[:10]

        desc_normalized = HashGenerator._normalize_text(description)
        amount_str = f"{float(amount):.2f}"
        if user_id:
            composite = f"{user_id}|{date_str}|{desc_normalized}|{amount_str}|{file_hash}|{row_number}"
        else:
            composite = f"{date_str}|{desc_normalized}|{amount_str}|{file_hash}|{row_number}"

        return hashlib.sha256(composite.encode('utf-8')).hexdigest()

    @staticmethod
    def hash_duplicate_group(
        description: str,
        amount: float,
        date_val: Optional[Union[date, str]] = None,
        tx_type: Optional[str] = None,
    ) -> str:
        """Generate hash for duplicate group identification"""
        desc_normalized = HashGenerator._normalize_for_duplicate(description)
        amount_str = f"{float(amount):.2f}"
        composite = f"{desc_normalized}|{amount_str}"
        if tx_type:
            composite += f"|{tx_type}"
        if date_val:
            date_str = date_val.isoformat() if isinstance(date_val, date) else str(date_val)[:10]
            composite += f"|{date_str}"
        return hashlib.sha256(composite.encode('utf-8')).hexdigest()

    @staticmethod
    def _normalize_text(text: str) -> str:
        if not text:
            return ""
        text = text.strip().lower()
        return " ".join(text.split())

    @staticmethod
    def _normalize_for_duplicate(description: str) -> str:
        if not description:
            return ""
        text = HashGenerator._normalize_text(description)
        text = re.sub(r'\b\d{4,}\b', '', text)
        text = re.sub(r'\*+\d+', '', text)
        text = re.sub(r'x+\d+', '', text)
        text = re.sub(r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}', '', text)
        text = re.sub(r'\s+[a-z]{2}\s*$', '', text)
        return " ".join(text.split()).strip()

    @staticmethod
    def verify_file_hash(content: Union[bytes, str], expected_hash: str) -> bool:
        return HashGenerator.hash_file_content(content) == expected_hash

    @staticmethod
    def verify_transaction_hash(
        date_val: Union[date, str],
        description: str,
        amount: float,
        file_hash: str,
        row_number: int,
        expected_hash: str,
        user_id: Optional[str] = None,
    ) -> bool:
        actual_hash = HashGenerator.hash_transaction(
            date_val, description, amount, file_hash, row_number, user_id=user_id
        )
        return actual_hash == expected_hash


def hash_file(content: Union[bytes, str]) -> str:
    return HashGenerator.hash_file_content(content)


def hash_transaction(
    date_val: Union[date, str],
    description: str,
    amount: float,
    file_hash: str,
    row_number: int,
    user_id: Optional[str] = None,
) -> str:
    return HashGenerator.hash_transaction(
        date_val, description, amount, file_hash, row_number, user_id=user_id
    )


def hash_duplicate_group(
    description: str,
    amount: float,
    date_val: Optional[Union[date, str]] = None,
    tx_type: Optional[str] = None,
) -> str:
    return HashGenerator.hash_duplicate_group(description, amount, date_val, tx_type)
