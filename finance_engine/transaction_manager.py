"""
AI Personal Finance Manager - Transaction Manager

Handles CSV/Excel ingestion, manual/NL entry, UPI/bank webhook ingestion,
user-scoped SHA256 lineage, and cross-ledger duplicate detection.
"""

import uuid
from datetime import datetime, date
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import pandas as pd

from database.db_manager import DatabaseManager, get_db_manager
from database.models import Transaction, File, Upload
from parsers.csv_parser import CSVParser
from parsers.excel_parser import ExcelParser
from utils.hashing import HashGenerator
from utils.normalizer import DataNormalizer
from utils.logger import get_logger, get_audit_logger

logger = get_logger(__name__)


class TransactionManager:
    """Manages ingestion, normalization, categorization, and retrieval of transactions."""

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        self.db = db_manager or get_db_manager()
        self.audit_logger = get_audit_logger()
        self.normalizer = DataNormalizer()
        self.csv_parser = CSVParser()
        self.excel_parser = ExcelParser()

    def process_file(
        self,
        file_path: str,
        user_id: str,
        column_mapping: Optional[Dict[str, str]] = None,
        currency: str = "INR",
        account_id: Optional[str] = None,
    ) -> Tuple[str, int, List[str]]:
        if not user_id:
            raise ValueError("user_id is required for multi-tenant isolation")

        path = Path(file_path)
        errors: List[str] = []

        with open(path, 'rb') as f:
            file_content = f.read()

        file_hash = HashGenerator.hash_file_content(file_content)
        file_record = File(
            file_hash=file_hash,
            filename=path.name,
            file_size=len(file_content),
            mime_type=self._get_mime_type(path.suffix),
        )
        self.db.insert_file(file_record)

        upload_id = str(uuid.uuid4())
        upload = Upload(
            upload_id=upload_id,
            file_hash=file_hash,
            user_id=user_id,
            status="processing",
        )
        self.db.insert_upload(upload)

        try:
            df = self._parse_file(path)
            if df is None or df.empty:
                self.db.update_upload_status(upload_id, "failed", error_message="Empty file", record_count=0)
                return upload_id, 0, ["Uploaded file contains no rows."]

            df = self._map_columns(df, column_mapping)
            transactions: List[Transaction] = []

            for idx, row in df.iterrows():
                try:
                    tx = self._create_transaction(
                        row=row,
                        upload_id=upload_id,
                        file_hash=file_hash,
                        row_number=int(idx) + 1,
                        user_id=user_id,
                        default_currency=currency,
                        account_id=account_id,
                    )
                    if tx:
                        transactions.append(tx)
                except Exception as e:
                    errors.append(f"Row {int(idx) + 1}: {str(e)}")

            transactions = self._detect_duplicates(transactions, user_id=user_id)
            inserted_count = self.db.insert_transactions_batch(transactions)
            self.db.update_upload_status(upload_id, "completed", record_count=inserted_count)
            self.audit_logger.file_uploaded(file_hash, path.name, user_id)
            self.audit_logger.transactions_imported(upload_id, inserted_count, user_id)
            return upload_id, inserted_count, errors
        except Exception as e:
            self.db.update_upload_status(upload_id, "failed", error_message=str(e), record_count=0)
            raise

    def add_manual_transaction(
        self,
        user_id: str,
        tx_date: date,
        description: str,
        amount: float,
        transaction_type: str = "debit",
        category: Optional[str] = None,
        merchant: Optional[str] = None,
        currency: str = "INR",
        payment_rail: Optional[str] = None,
        upi_vpa: Optional[str] = None,
        account_id: Optional[str] = None,
        source_type: str = "manual",
        external_tx_id: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> Transaction:
        """Create and persist a single manual, NL-parsed, or webhook transaction."""
        norm_desc = self.normalizer.normalize_description(description)
        norm_amount = abs(float(amount))
        resolved_merchant = merchant or self.normalizer.extract_merchant(norm_desc)
        resolved_rail = payment_rail or self.normalizer.extract_payment_rail(norm_desc)
        resolved_vpa = upi_vpa or self.normalizer.extract_upi_vpa(norm_desc)
        resolved_cat = category or self.normalizer.categorize_transaction(
            norm_desc, norm_amount, transaction_type=transaction_type
        )

        # Ensure synthetic file/upload lineage exists for manual/webhook entries
        synthetic_key = f"{source_type}_{user_id}"
        file_hash = HashGenerator.hash_file_content(synthetic_key)
        self.db.insert_file(File(
            file_hash=file_hash,
            filename=f"{source_type}_stream.json",
            file_size=0,
            mime_type="application/json",
        ))
        upload_id = str(uuid.uuid4())
        self.db.insert_upload(Upload(
            upload_id=upload_id,
            file_hash=file_hash,
            user_id=user_id,
            status="completed",
            record_count=1,
        ))

        unique_seed = external_tx_id or str(uuid.uuid4())
        tx_hash = HashGenerator.hash_transaction(
            tx_date, f"{norm_desc}|{unique_seed}", norm_amount, file_hash, 1, user_id=user_id
        )

        tx = Transaction(
            transaction_hash=tx_hash,
            upload_id=upload_id,
            file_hash=file_hash,
            user_id=user_id,
            row_number=1,
            date=tx_date,
            description=norm_desc,
            amount=norm_amount,
            currency=self.normalizer.normalize_currency(currency),
            transaction_type=transaction_type,
            category=resolved_cat,
            merchant=resolved_merchant,
            category_confidence=0.92,
            source_type=source_type,
            account_id=account_id,
            payment_rail=resolved_rail,
            upi_vpa=resolved_vpa,
            external_tx_id=external_tx_id,
            notes=notes,
        )

        self.db.insert_transaction(tx)

        # Update linked account balance if associated
        if account_id:
            delta = norm_amount if transaction_type == 'credit' else -norm_amount
            self.db.adjust_account_balance_delta(account_id, user_id, delta)

        return tx

    def _parse_file(self, file_path: Path) -> Optional[pd.DataFrame]:
        suffix = file_path.suffix.lower()
        if suffix == '.csv':
            return self.csv_parser.parse(str(file_path))
        elif suffix in ('.xlsx', '.xls'):
            return self.excel_parser.parse(str(file_path))
        else:
            raise ValueError(f"Unsupported file format: {suffix}")

    def _get_mime_type(self, suffix: str) -> str:
        mime_types = {
            '.csv': 'text/csv',
            '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            '.xls': 'application/vnd.ms-excel',
        }
        return mime_types.get(suffix.lower(), 'application/octet-stream')

    def _map_columns(self, df: pd.DataFrame, custom_mapping: Optional[Dict[str, str]]) -> pd.DataFrame:
        df = df.copy()
        df.columns = [str(col).strip() for col in df.columns]
        detected = self.csv_parser.detect_columns(df)
        if custom_mapping:
            detected.update({k: v for k, v in custom_mapping.items() if v in df.columns})
        standardized = self.csv_parser.standardize_columns(df, detected)
        standardized.columns = [str(col).lower().strip() for col in standardized.columns]
        return standardized

    def _create_transaction(
        self,
        row: pd.Series,
        upload_id: str,
        file_hash: str,
        row_number: int,
        user_id: str,
        default_currency: str = "INR",
        account_id: Optional[str] = None,
    ) -> Optional[Transaction]:
        if 'date' not in row or 'description' not in row:
            raise ValueError("Missing required 'date' or 'description' column")

        date_val = self.normalizer.normalize_date(row.get('date'))
        if not date_val:
            raise ValueError(f"Invalid date: {row.get('date')}")

        raw_desc = row.get('description')
        if pd.isna(raw_desc) or str(raw_desc).strip() == "":
            raise ValueError("Empty description")
        description = self.normalizer.normalize_description(str(raw_desc))

        debit = row.get('debit')
        credit = row.get('credit')
        single_amount = row.get('amount')

        amount = 0.0
        tx_type: Optional[str] = None

        if pd.notna(debit) and str(debit).strip() not in ("", "0", "0.0", "0.00"):
            amount = self.normalizer.normalize_amount(debit)
            tx_type = "debit"
        elif pd.notna(credit) and str(credit).strip() not in ("", "0", "0.0", "0.00"):
            amount = self.normalizer.normalize_amount(credit)
            tx_type = "credit"
        elif pd.notna(single_amount) and str(single_amount).strip() != "":
            signed = self.normalizer.normalize_amount(single_amount)
            row_type = str(row.get('type', row.get('transaction_type', ''))).strip().lower()
            if row_type in ('credit', 'cr', 'deposit'):
                tx_type = 'credit'
            elif row_type in ('debit', 'dr', 'withdrawal'):
                tx_type = 'debit'
            else:
                tx_type = 'debit' if signed < 0 or not any(k in description.lower() for k in ('salary', 'credit', 'refund', 'deposit')) else 'credit'
            amount = abs(signed)
        else:
            return None

        amount = abs(float(amount))
        if amount == 0.0:
            return None

        tx_hash = HashGenerator.hash_transaction(
            date_val, description, amount, file_hash, row_number, user_id=user_id
        )

        raw_cat = row.get("category")
        if pd.isna(raw_cat) or str(raw_cat).strip() == "":
            category = self.normalizer.categorize_transaction(description, amount, transaction_type=tx_type)
        else:
            category = str(raw_cat).strip()

        merchant = self.normalizer.extract_merchant(description)
        payment_rail = self.normalizer.extract_payment_rail(description)
        upi_vpa = self.normalizer.extract_upi_vpa(description)
        currency = self.normalizer.normalize_currency(str(row.get("currency") or default_currency))

        return Transaction(
            transaction_hash=tx_hash,
            upload_id=upload_id,
            file_hash=file_hash,
            user_id=user_id,
            row_number=row_number,
            date=date_val,
            description=description,
            amount=amount,
            currency=currency,
            transaction_type=tx_type,
            category=category,
            merchant=merchant,
            category_confidence=0.90,
            source_type="csv_upload",
            account_id=account_id,
            payment_rail=payment_rail,
            upi_vpa=upi_vpa,
        )

    def get_categories(self, user_id: str) -> List[str]:
        user_cats = set(self.db.get_user_categories(user_id))
        merged = sorted(user_cats | set(self.normalizer.DEFAULT_CATEGORIES))
        return merged

    def get_transactions(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        category: Optional[str] = None,
        transaction_type: Optional[str] = None,
        payment_rail: Optional[str] = None,
        search: Optional[str] = None,
        include_duplicates: bool = False,
        limit: Optional[int] = 200,
        offset: int = 0,
    ) -> List[Transaction]:
        return self.db.get_transactions(
            user_id=user_id,
            start_date=start_date,
            end_date=end_date,
            category=category,
            transaction_type=transaction_type,
            payment_rail=payment_rail,
            search=search,
            include_duplicates=include_duplicates,
            limit=limit,
            offset=offset,
        )

    def _detect_duplicates(self, transactions: List[Transaction], user_id: str) -> List[Transaction]:
        """Detect duplicates both within the uploaded batch AND against existing user ledger."""
        existing = self.db.get_transactions(user_id=user_id, include_duplicates=False, limit=2000)
        existing_groups: Dict[str, str] = {}
        for ex in existing:
            gh = HashGenerator.hash_duplicate_group(ex.description, ex.amount, ex.date, ex.transaction_type)
            existing_groups.setdefault(gh, ex.transaction_hash)

        batch_groups: Dict[str, List[Transaction]] = {}
        for tx in transactions:
            gh = HashGenerator.hash_duplicate_group(tx.description, tx.amount, tx.date, tx.transaction_type)
            if gh in existing_groups:
                tx.duplicate_flag = True
                tx.similarity_score = 0.98
                tx.duplicate_group_id = existing_groups[gh]
            else:
                batch_groups.setdefault(gh, []).append(tx)

        for group in batch_groups.values():
            if len(group) > 1:
                for i, tx in enumerate(group):
                    if i > 0:
                        tx.duplicate_flag = True
                        tx.similarity_score = 0.95
                        tx.duplicate_group_id = group[0].transaction_hash

        return transactions
