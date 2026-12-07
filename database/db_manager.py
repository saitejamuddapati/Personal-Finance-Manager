"""
AI Personal Finance Manager - Hardened Multi-Tenant Database Manager
"""

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple

from .models import (
    Transaction, File, Upload, Budget, Subscription, SavingsGoal,
    LinkedAccount, FinancialMetric, ChatMessage, AuditLog, Preference,
    User, TransactionVersion
)
from utils.crypto import get_encryptor, sha256_hex

PBKDF2_ITERATIONS = 600_000
MAX_FAILED_LOGIN_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


class DatabaseManager:
    """Central database manager with strict multi-tenant isolation and WAL concurrency."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.encryptor = get_encryptor()
        self._ensure_directory()
        self._init_database()

    def _ensure_directory(self):
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def get_connection(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA busy_timeout = 5000")
        try:
            yield conn
        finally:
            conn.close()

    def _table_exists(self, conn: sqlite3.Connection, table: str) -> bool:
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (table,),
        ).fetchone()
        return row is not None

    def _get_columns(self, conn: sqlite3.Connection, table: str) -> set:
        rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
        return {r["name"] for r in rows}

    def _add_column_if_missing(self, conn: sqlite3.Connection, table: str, column: str, ddl_type: str):
        if not self._table_exists(conn, table):
            return
        cols = self._get_columns(conn, table)
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}")

    def _migrate_existing_schema(self, conn: sqlite3.Connection):
        """Safely upgrade an existing v1 SQLite database without losing data."""
        if self._table_exists(conn, "users"):
            self._add_column_if_missing(conn, "users", "email", "VARCHAR(255)")
            self._add_column_if_missing(conn, "users", "full_name", "VARCHAR(120)")
            self._add_column_if_missing(conn, "users", "password_iterations", "INTEGER DEFAULT 100000")
            self._add_column_if_missing(conn, "users", "role", "VARCHAR(30) DEFAULT 'user'")
            self._add_column_if_missing(conn, "users", "token_version", "INTEGER DEFAULT 1")
            self._add_column_if_missing(conn, "users", "failed_attempts", "INTEGER DEFAULT 0")
            self._add_column_if_missing(conn, "users", "locked_until", "TIMESTAMP")
            self._add_column_if_missing(conn, "users", "last_login", "TIMESTAMP")
            self._add_column_if_missing(conn, "users", "preferred_currency", "VARCHAR(3) DEFAULT 'INR'")

        if self._table_exists(conn, "transactions"):
            self._add_column_if_missing(conn, "transactions", "user_id", "VARCHAR(36)")
            self._add_column_if_missing(conn, "transactions", "source_type", "VARCHAR(30) DEFAULT 'csv_upload'")
            self._add_column_if_missing(conn, "transactions", "account_id", "VARCHAR(36)")
            self._add_column_if_missing(conn, "transactions", "payment_rail", "VARCHAR(30) DEFAULT 'OTHER'")
            self._add_column_if_missing(conn, "transactions", "upi_vpa", "VARCHAR(120)")
            self._add_column_if_missing(conn, "transactions", "external_tx_id", "VARCHAR(128)")
            self._add_column_if_missing(conn, "transactions", "notes", "TEXT")

        if self._table_exists(conn, "budgets"):
            self._add_column_if_missing(conn, "budgets", "notes", "TEXT")

        if self._table_exists(conn, "subscriptions"):
            self._add_column_if_missing(conn, "subscriptions", "category", "VARCHAR(50) DEFAULT 'Subscriptions'")
            self._add_column_if_missing(conn, "subscriptions", "auto_detected", "BOOLEAN DEFAULT TRUE")

        # Normalize legacy username-based user_id references -> immutable UUID users.user_id
        if self._table_exists(conn, "users"):
            users = conn.execute("SELECT user_id, username FROM users").fetchall()
            for u in users:
                uid, uname = u["user_id"], u["username"]
                for tbl in ("uploads", "budgets", "subscriptions", "chat_history", "audit_logs", "financial_metrics"):
                    if self._table_exists(conn, tbl):
                        conn.execute(f"UPDATE {tbl} SET user_id = ? WHERE user_id = ?", (uid, uname))
                if self._table_exists(conn, "preferences"):
                    # Avoid unique constraint collision if both exist
                    conn.execute(
                        "UPDATE OR IGNORE preferences SET user_id = ? WHERE user_id = ?",
                        (uid, uname),
                    )
                    conn.execute("DELETE FROM preferences WHERE user_id = ?", (uname,))

        # Backfill transactions.user_id from uploads.user_id
        if self._table_exists(conn, "transactions") and self._table_exists(conn, "uploads"):
            conn.execute("""
                UPDATE transactions
                SET user_id = (SELECT u.user_id FROM uploads u WHERE u.upload_id = transactions.upload_id)
                WHERE user_id IS NULL OR user_id = ''
            """)

        conn.commit()

    def _init_database(self):
        schema_path = Path(__file__).parent / 'schema.sql'
        with self.get_connection() as conn:
            self._migrate_existing_schema(conn)
            if schema_path.exists():
                with open(schema_path, 'r', encoding='utf-8') as f:
                    schema = f.read()
                conn.executescript(schema)
                conn.commit()

    # ==================== User & Auth Operations ====================

    def _hash_password(self, password: str, salt_bytes: bytes, iterations: int = PBKDF2_ITERATIONS) -> str:
        key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt_bytes, iterations)
        return key.hex()

    def _row_to_user(self, row: sqlite3.Row) -> User:
        keys = set(row.keys())
        return User(
            user_id=row['user_id'],
            username=row['username'],
            password_hash=row['password_hash'],
            salt=row['salt'],
            email=row['email'] if 'email' in keys else None,
            full_name=row['full_name'] if 'full_name' in keys else None,
            password_iterations=int(row['password_iterations'] or 100000) if 'password_iterations' in keys else 100000,
            role=row['role'] if 'role' in keys and row['role'] else 'user',
            token_version=int(row['token_version'] or 1) if 'token_version' in keys else 1,
            failed_attempts=int(row['failed_attempts'] or 0) if 'failed_attempts' in keys else 0,
            locked_until=datetime.fromisoformat(row['locked_until']) if 'locked_until' in keys and row['locked_until'] else None,
            last_login=datetime.fromisoformat(row['last_login']) if 'last_login' in keys and row['last_login'] else None,
            preferred_currency=row['preferred_currency'] if 'preferred_currency' in keys and row['preferred_currency'] else 'INR',
            created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else None,
        )

    def create_user(
        self,
        username: str,
        password: str,
        email: Optional[str] = None,
        full_name: Optional[str] = None,
        preferred_currency: str = "INR",
    ) -> Optional[User]:
        username_clean = username.strip()
        if self.get_user(username_clean):
            return None

        user_id = str(uuid.uuid4())
        salt = os.urandom(32)
        pw_hash = self._hash_password(password, salt, PBKDF2_ITERATIONS)
        now = datetime.utcnow().isoformat()

        with self.get_connection() as conn:
            try:
                conn.execute(
                    """
                    INSERT INTO users (
                        user_id, username, email, full_name, password_hash, salt,
                        password_iterations, role, token_version, failed_attempts,
                        preferred_currency, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'user', 1, 0, ?, ?)
                    """,
                    (
                        user_id, username_clean, email, full_name, pw_hash, salt.hex(),
                        PBKDF2_ITERATIONS, preferred_currency, now,
                    ),
                )
                conn.commit()
                return self.get_user_by_id(user_id)
            except sqlite3.IntegrityError:
                return None

    def get_user(self, username: str) -> Optional[User]:
        with self.get_connection() as conn:
            row = conn.execute("SELECT * FROM users WHERE LOWER(username) = LOWER(?)", (username.strip(),)).fetchone()
            return self._row_to_user(row) if row else None

    def get_user_by_id(self, user_id: str) -> Optional[User]:
        with self.get_connection() as conn:
            row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
            return self._row_to_user(row) if row else None

    def authenticate_user(self, username: str, password: str) -> Tuple[Optional[User], Optional[str]]:
        """
        Verify credentials with constant-time comparison and server-side lockout.
        Returns (User, None) on success or (None, error_reason) on failure.
        """
        user = self.get_user(username)
        if not user:
            # Perform dummy PBKDF2 to equalize response timing against username enumeration
            hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), b'dummy-salt-padding-32-bytes-long', 100000)
            return None, "invalid_credentials"

        now = datetime.utcnow()
        if user.locked_until and user.locked_until > now:
            remaining = int((user.locked_until - now).total_seconds())
            return None, f"locked:{remaining}"

        salt_bytes = bytes.fromhex(user.salt)
        iterations = user.password_iterations or 100000
        candidate_hash = self._hash_password(password, salt_bytes, iterations)

        if not hmac.compare_digest(candidate_hash, user.password_hash):
            new_attempts = user.failed_attempts + 1
            locked_until = None
            if new_attempts >= MAX_FAILED_LOGIN_ATTEMPTS:
                locked_until = (now + timedelta(minutes=LOCKOUT_MINUTES)).isoformat()
            with self.get_connection() as conn:
                conn.execute(
                    "UPDATE users SET failed_attempts = ?, locked_until = ? WHERE user_id = ?",
                    (new_attempts, locked_until, user.user_id),
                )
                conn.commit()
            if locked_until:
                return None, f"locked:{LOCKOUT_MINUTES * 60}"
            return None, "invalid_credentials"

        # Transparently upgrade legacy 100k-iteration passwords to 600k iterations
        with self.get_connection() as conn:
            if iterations < PBKDF2_ITERATIONS:
                new_salt = os.urandom(32)
                new_hash = self._hash_password(password, new_salt, PBKDF2_ITERATIONS)
                conn.execute(
                    """
                    UPDATE users
                    SET password_hash = ?, salt = ?, password_iterations = ?,
                        failed_attempts = 0, locked_until = NULL, last_login = ?
                    WHERE user_id = ?
                    """,
                    (new_hash, new_salt.hex(), PBKDF2_ITERATIONS, now.isoformat(), user.user_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE users
                    SET failed_attempts = 0, locked_until = NULL, last_login = ?
                    WHERE user_id = ?
                    """,
                    (now.isoformat(), user.user_id),
                )
            conn.commit()

        return self.get_user_by_id(user.user_id), None

    def update_user_password(self, user_id: str, new_password: str) -> bool:
        salt = os.urandom(32)
        pw_hash = self._hash_password(new_password, salt, PBKDF2_ITERATIONS)
        with self.get_connection() as conn:
            cur = conn.execute(
                """
                UPDATE users
                SET password_hash = ?, salt = ?, password_iterations = ?,
                    token_version = token_version + 1
                WHERE user_id = ?
                """,
                (pw_hash, salt.hex(), PBKDF2_ITERATIONS, user_id),
            )
            conn.execute(
                "UPDATE user_sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL",
                (datetime.utcnow().isoformat(), user_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def update_user_profile(
        self,
        user_id: str,
        full_name: Optional[str] = None,
        email: Optional[str] = None,
        preferred_currency: Optional[str] = None,
    ) -> Optional[User]:
        updates = []
        params: List[Any] = []
        if full_name is not None:
            updates.append("full_name = ?")
            params.append(full_name.strip())
        if email is not None:
            updates.append("email = ?")
            params.append(email.strip())
        if preferred_currency is not None:
            updates.append("preferred_currency = ?")
            params.append(preferred_currency.upper())
        if not updates:
            return self.get_user_by_id(user_id)
        params.append(user_id)
        with self.get_connection() as conn:
            conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE user_id = ?", params)
            conn.commit()
        return self.get_user_by_id(user_id)

    # ==================== Session / Refresh Token Operations ====================

    def create_session(
        self,
        user_id: str,
        refresh_token: str,
        expires_at: datetime,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> str:
        session_id = str(uuid.uuid4())
        token_hash = sha256_hex(refresh_token)
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO user_sessions (
                    session_id, user_id, refresh_token_hash, user_agent, ip_address, expires_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id, user_id, token_hash, user_agent, ip_address,
                    expires_at.isoformat(), datetime.utcnow().isoformat(),
                ),
            )
            conn.commit()
        return session_id

    def get_active_session(self, refresh_token: str) -> Optional[Dict[str, Any]]:
        token_hash = sha256_hex(refresh_token)
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM user_sessions WHERE refresh_token_hash = ?",
                (token_hash,),
            ).fetchone()
            if not row:
                return None
            if row["revoked_at"] is not None:
                return None
            if datetime.fromisoformat(row["expires_at"]) <= datetime.utcnow():
                return None
            return dict(row)

    def revoke_session(self, refresh_token: str) -> bool:
        token_hash = sha256_hex(refresh_token)
        with self.get_connection() as conn:
            cur = conn.execute(
                "UPDATE user_sessions SET revoked_at = ? WHERE refresh_token_hash = ? AND revoked_at IS NULL",
                (datetime.utcnow().isoformat(), token_hash),
            )
            conn.commit()
            return cur.rowcount > 0

    def revoke_all_user_sessions(self, user_id: str) -> int:
        now = datetime.utcnow().isoformat()
        with self.get_connection() as conn:
            cur = conn.execute(
                "UPDATE user_sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL",
                (now, user_id),
            )
            conn.execute(
                "UPDATE users SET token_version = token_version + 1 WHERE user_id = ?",
                (user_id,),
            )
            conn.commit()
            return cur.rowcount

    def list_user_sessions(self, user_id: str) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT session_id, user_agent, ip_address, expires_at, revoked_at, created_at
                FROM user_sessions
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT 20
                """,
                (user_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    # ==================== Transaction Operations (Tenant-Isolated) ====================

    def insert_transaction(self, transaction: Transaction) -> bool:
        query = """
            INSERT OR REPLACE INTO transactions (
                transaction_hash, upload_id, file_hash, user_id, row_number,
                date, description, amount, currency, transaction_type,
                category, merchant, category_confidence,
                source_type, account_id, payment_rail, upi_vpa, external_tx_id, notes,
                duplicate_flag, similarity_score, duplicate_group_id,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        now = datetime.utcnow().isoformat()
        with self.get_connection() as conn:
            try:
                conn.execute(query, (
                    transaction.transaction_hash,
                    transaction.upload_id,
                    transaction.file_hash,
                    transaction.user_id,
                    transaction.row_number,
                    transaction.date.isoformat() if isinstance(transaction.date, date) else str(transaction.date)[:10],
                    transaction.description,
                    float(transaction.amount),
                    transaction.currency,
                    transaction.transaction_type,
                    transaction.category,
                    transaction.merchant,
                    transaction.category_confidence,
                    transaction.source_type,
                    transaction.account_id,
                    transaction.payment_rail,
                    transaction.upi_vpa,
                    transaction.external_tx_id,
                    transaction.notes,
                    int(bool(transaction.duplicate_flag)),
                    transaction.similarity_score,
                    transaction.duplicate_group_id,
                    now,
                    now,
                ))
                conn.commit()
                return True
            except Exception as e:
                print(f"Error inserting transaction: {e}")
                return False

    def insert_transactions_batch(self, transactions: List[Transaction]) -> int:
        if not transactions:
            return 0
        query = """
            INSERT OR REPLACE INTO transactions (
                transaction_hash, upload_id, file_hash, user_id, row_number,
                date, description, amount, currency, transaction_type,
                category, merchant, category_confidence,
                source_type, account_id, payment_rail, upi_vpa, external_tx_id, notes,
                duplicate_flag, similarity_score, duplicate_group_id,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        now = datetime.utcnow().isoformat()
        rows_data = [
            (
                tx.transaction_hash,
                tx.upload_id,
                tx.file_hash,
                tx.user_id,
                tx.row_number,
                tx.date.isoformat() if isinstance(tx.date, date) else str(tx.date)[:10],
                tx.description,
                float(tx.amount),
                tx.currency,
                tx.transaction_type,
                tx.category,
                tx.merchant,
                tx.category_confidence,
                tx.source_type,
                tx.account_id,
                tx.payment_rail,
                tx.upi_vpa,
                tx.external_tx_id,
                tx.notes,
                int(bool(tx.duplicate_flag)),
                tx.similarity_score,
                tx.duplicate_group_id,
                now,
                now,
            )
            for tx in transactions
        ]
        with self.get_connection() as conn:
            try:
                conn.executemany(query, rows_data)
                conn.commit()
                return len(rows_data)
            except Exception as e:
                print(f"Error in batch insert: {e}")
                conn.rollback()
                return 0

    def get_transaction(self, transaction_hash: str, user_id: str) -> Optional[Transaction]:
        """Strictly tenant-isolated single transaction lookup."""
        query = """
            SELECT t.* FROM transactions t
            LEFT JOIN uploads u ON t.upload_id = u.upload_id
            WHERE t.transaction_hash = ? AND COALESCE(t.user_id, u.user_id) = ?
        """
        with self.get_connection() as conn:
            row = conn.execute(query, (transaction_hash, user_id)).fetchone()
            return Transaction.from_row(row) if row else None

    def get_transactions(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        category: Optional[str] = None,
        merchant: Optional[str] = None,
        transaction_type: Optional[str] = None,
        payment_rail: Optional[str] = None,
        search: Optional[str] = None,
        include_duplicates: bool = False,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> List[Transaction]:
        query = """
            SELECT t.* FROM transactions t
            LEFT JOIN uploads u ON t.upload_id = u.upload_id
            WHERE COALESCE(t.user_id, u.user_id) = ?
        """
        params: List[Any] = [user_id]

        if start_date:
            query += " AND t.date >= ?"
            params.append(start_date.isoformat())
        if end_date:
            query += " AND t.date <= ?"
            params.append(end_date.isoformat())
        if category:
            query += " AND LOWER(t.category) = LOWER(?)"
            params.append(category)
        if merchant:
            query += " AND LOWER(t.merchant) LIKE LOWER(?)"
            params.append(f"%{merchant}%")
        if transaction_type:
            query += " AND t.transaction_type = ?"
            params.append(transaction_type)
        if payment_rail:
            query += " AND t.payment_rail = ?"
            params.append(payment_rail)
        if search:
            query += " AND (LOWER(t.description) LIKE LOWER(?) OR LOWER(COALESCE(t.merchant,'')) LIKE LOWER(?) OR LOWER(COALESCE(t.category,'')) LIKE LOWER(?))"
            like_val = f"%{search}%"
            params.extend([like_val, like_val, like_val])
        if not include_duplicates:
            query += " AND (t.duplicate_flag = FALSE OR t.duplicate_flag = 0)"

        query += " ORDER BY t.date DESC, t.created_at DESC"

        if limit is not None:
            query += " LIMIT ? OFFSET ?"
            params.extend([int(limit), max(0, int(offset))])

        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [Transaction.from_row(r) for r in rows]

    def update_transaction(
        self,
        transaction_hash: str,
        user_id: str,
        category: Optional[str] = None,
        description: Optional[str] = None,
        amount: Optional[float] = None,
        notes: Optional[str] = None,
        merchant: Optional[str] = None,
        reason: str = "Manual User Edit",
    ) -> Optional[Transaction]:
        """Update transaction with ownership verification and immutable version history."""
        tx = self.get_transaction(transaction_hash, user_id)
        if not tx:
            return None

        with self.get_connection() as conn:
            try:
                v_row = conn.execute(
                    "SELECT COALESCE(MAX(version_number), 0) + 1 FROM transaction_versions WHERE transaction_hash = ?",
                    (transaction_hash,),
                ).fetchone()
                next_version = v_row[0]

                conn.execute(
                    """
                    INSERT INTO transaction_versions (
                        version_id, transaction_hash, version_number,
                        category, description, amount, updated_at, updated_by, change_reason
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        transaction_hash,
                        next_version,
                        tx.category,
                        tx.description,
                        tx.amount,
                        datetime.utcnow().isoformat(),
                        user_id,
                        reason,
                    ),
                )

                updates = ["updated_at = ?"]
                params: List[Any] = [datetime.utcnow().isoformat()]
                if category is not None:
                    updates.append("category = ?")
                    params.append(category.strip())
                if description is not None:
                    updates.append("description = ?")
                    params.append(description.strip())
                if amount is not None:
                    updates.append("amount = ?")
                    params.append(abs(float(amount)))
                if notes is not None:
                    updates.append("notes = ?")
                    params.append(notes)
                if merchant is not None:
                    updates.append("merchant = ?")
                    params.append(merchant.strip())

                params.extend([transaction_hash, user_id])
                conn.execute(
                    f"UPDATE transactions SET {', '.join(updates)} WHERE transaction_hash = ? AND user_id = ?",
                    params,
                )
                conn.commit()
            except Exception as e:
                print(f"Error updating transaction: {e}")
                conn.rollback()
                return None

        return self.get_transaction(transaction_hash, user_id)

    def update_transaction_category(
        self,
        transaction_hash: str,
        new_category: str,
        user_id: str,
        reason: str = "Manual User Override",
    ) -> bool:
        updated = self.update_transaction(
            transaction_hash=transaction_hash,
            user_id=user_id,
            category=new_category,
            reason=reason,
        )
        return updated is not None

    def delete_transaction(self, transaction_hash: str, user_id: str) -> bool:
        tx = self.get_transaction(transaction_hash, user_id)
        if not tx:
            return False
        with self.get_connection() as conn:
            conn.execute("DELETE FROM vector_index WHERE transaction_hash = ?", (transaction_hash,))
            conn.execute("DELETE FROM transaction_versions WHERE transaction_hash = ?", (transaction_hash,))
            cur = conn.execute(
                "DELETE FROM transactions WHERE transaction_hash = ? AND user_id = ?",
                (transaction_hash, user_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def get_transaction_versions(self, transaction_hash: str, user_id: str) -> List[Dict[str, Any]]:
        if not self.get_transaction(transaction_hash, user_id):
            return []
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM transaction_versions WHERE transaction_hash = ? ORDER BY version_number DESC",
                (transaction_hash,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_user_categories(self, user_id: str) -> List[str]:
        with self.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT t.category FROM transactions t
                LEFT JOIN uploads u ON t.upload_id = u.upload_id
                WHERE COALESCE(t.user_id, u.user_id) = ? AND t.category IS NOT NULL
                ORDER BY t.category
                """,
                (user_id,),
            ).fetchall()
            return [r["category"] for r in rows]

    # ==================== File & Upload Operations ====================

    def insert_file(self, file: File) -> bool:
        query = """
            INSERT OR IGNORE INTO files (
                file_hash, filename, file_size, mime_type, processed_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
        """
        now = datetime.utcnow().isoformat()
        with self.get_connection() as conn:
            conn.execute(query, (file.file_hash, file.filename, file.file_size, file.mime_type, now, now))
            conn.commit()
            return True

    def insert_upload(self, upload: Upload) -> bool:
        query = """
            INSERT INTO uploads (
                upload_id, file_hash, user_id, uploaded_at, status, error_message, record_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        with self.get_connection() as conn:
            conn.execute(
                query,
                (
                    upload.upload_id, upload.file_hash, upload.user_id,
                    datetime.utcnow().isoformat(), upload.status,
                    upload.error_message, upload.record_count,
                ),
            )
            conn.commit()
            return True

    def update_upload_status(
        self,
        upload_id: str,
        status: str,
        error_message: Optional[str] = None,
        record_count: Optional[int] = None,
    ) -> bool:
        query = "UPDATE uploads SET status = ?"
        params: List[Any] = [status]
        if error_message is not None:
            query += ", error_message = ?"
            params.append(error_message)
        if record_count is not None:
            query += ", record_count = ?"
            params.append(record_count)
        query += " WHERE upload_id = ?"
        params.append(upload_id)
        with self.get_connection() as conn:
            conn.execute(query, params)
            conn.commit()
            return True

    def get_user_uploads(self, user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT u.upload_id, u.file_hash, f.filename, f.file_size, u.uploaded_at, u.status, u.record_count
                FROM uploads u
                JOIN files f ON u.file_hash = f.file_hash
                WHERE u.user_id = ?
                ORDER BY u.uploaded_at DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    # ==================== Budget Operations ====================

    def insert_budget(self, budget: Budget) -> bool:
        query = """
            INSERT INTO budgets (
                budget_id, user_id, category, amount, currency, period,
                start_date, end_date, alert_threshold, is_active, notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        now = datetime.utcnow().isoformat()
        with self.get_connection() as conn:
            conn.execute(query, (
                budget.budget_id,
                budget.user_id,
                budget.category,
                budget.amount,
                budget.currency,
                budget.period,
                budget.start_date.isoformat() if isinstance(budget.start_date, date) else budget.start_date,
                budget.end_date.isoformat() if isinstance(budget.end_date, date) else budget.end_date,
                budget.alert_threshold,
                int(bool(budget.is_active)),
                budget.notes,
                now,
                now,
            ))
            conn.commit()
            return True

    def get_budgets(self, user_id: str, active_only: bool = True) -> List[Budget]:
        query = "SELECT * FROM budgets WHERE user_id = ?"
        params: List[Any] = [user_id]
        if active_only:
            query += " AND is_active = TRUE"
        query += " ORDER BY category"
        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            keys_list = [set(r.keys()) for r in rows]
            return [
                Budget(
                    budget_id=r["budget_id"],
                    user_id=r["user_id"],
                    category=r["category"],
                    amount=float(r["amount"]),
                    currency=r["currency"] or "INR",
                    period=r["period"] or "monthly",
                    start_date=datetime.fromisoformat(r["start_date"]).date() if r["start_date"] else date.today(),
                    end_date=datetime.fromisoformat(r["end_date"]).date() if r["end_date"] else None,
                    alert_threshold=float(r["alert_threshold"] or 0.8),
                    is_active=bool(r["is_active"]),
                    notes=r["notes"] if "notes" in ks else None,
                    created_at=datetime.fromisoformat(r["created_at"]) if r["created_at"] else None,
                    updated_at=datetime.fromisoformat(r["updated_at"]) if r["updated_at"] else None,
                )
                for r, ks in zip(rows, keys_list)
            ]

    def update_budget(
        self,
        budget_id: str,
        user_id: str,
        amount: Optional[float] = None,
        alert_threshold: Optional[float] = None,
        period: Optional[str] = None,
        is_active: Optional[bool] = None,
        notes: Optional[str] = None,
    ) -> bool:
        updates = ["updated_at = ?"]
        params: List[Any] = [datetime.utcnow().isoformat()]
        if amount is not None:
            updates.append("amount = ?")
            params.append(float(amount))
        if alert_threshold is not None:
            updates.append("alert_threshold = ?")
            params.append(float(alert_threshold))
        if period is not None:
            updates.append("period = ?")
            params.append(period)
        if is_active is not None:
            updates.append("is_active = ?")
            params.append(int(bool(is_active)))
        if notes is not None:
            updates.append("notes = ?")
            params.append(notes)
        params.extend([budget_id, user_id])
        with self.get_connection() as conn:
            cur = conn.execute(
                f"UPDATE budgets SET {', '.join(updates)} WHERE budget_id = ? AND user_id = ?",
                params,
            )
            conn.commit()
            return cur.rowcount > 0

    def delete_budget(self, budget_id: str, user_id: str) -> bool:
        with self.get_connection() as conn:
            cur = conn.execute("DELETE FROM budgets WHERE budget_id = ? AND user_id = ?", (budget_id, user_id))
            conn.commit()
            return cur.rowcount > 0

    def get_budget_status(self, user_id: str) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            rows = conn.execute("SELECT * FROM budget_status WHERE user_id = ?", (user_id,)).fetchall()
            return [dict(r) for r in rows]

    # ==================== Subscription Operations ====================

    def insert_subscription(self, subscription: Subscription) -> bool:
        query = """
            INSERT INTO subscriptions (
                sub_id, user_id, merchant, amount, currency, frequency,
                last_charged, next_expected, confidence, status, category, auto_detected,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        now = datetime.utcnow().isoformat()
        with self.get_connection() as conn:
            conn.execute(query, (
                subscription.sub_id,
                subscription.user_id,
                subscription.merchant,
                float(subscription.amount),
                subscription.currency,
                subscription.frequency,
                subscription.last_charged.isoformat() if isinstance(subscription.last_charged, date) else subscription.last_charged,
                subscription.next_expected.isoformat() if isinstance(subscription.next_expected, date) else subscription.next_expected,
                float(subscription.confidence),
                subscription.status,
                subscription.category,
                int(bool(subscription.auto_detected)),
                now,
                now,
            ))
            conn.commit()
            return True

    def get_subscriptions(self, user_id: str, status: Optional[str] = None) -> List[Subscription]:
        query = "SELECT * FROM subscriptions WHERE user_id = ?"
        params: List[Any] = [user_id]
        if status:
            query += " AND status = ?"
            params.append(status)
        query += " ORDER BY next_expected"
        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            result = []
            for r in rows:
                ks = set(r.keys())
                result.append(Subscription(
                    sub_id=r["sub_id"],
                    user_id=r["user_id"],
                    merchant=r["merchant"],
                    amount=float(r["amount"]),
                    currency=r["currency"] or "INR",
                    frequency=r["frequency"],
                    last_charged=datetime.fromisoformat(r["last_charged"]).date() if r["last_charged"] else date.today(),
                    next_expected=datetime.fromisoformat(r["next_expected"]).date() if r["next_expected"] else None,
                    confidence=float(r["confidence"] or 0.0),
                    status=r["status"] or "active",
                    category=r["category"] if "category" in ks and r["category"] else "Subscriptions",
                    auto_detected=bool(r["auto_detected"]) if "auto_detected" in ks else True,
                    created_at=datetime.fromisoformat(r["created_at"]) if r["created_at"] else None,
                    updated_at=datetime.fromisoformat(r["updated_at"]) if r["updated_at"] else None,
                ))
            return result

    def update_subscription_status(self, sub_id: str, user_id: str, status: str) -> bool:
        with self.get_connection() as conn:
            cur = conn.execute(
                "UPDATE subscriptions SET status = ?, updated_at = ? WHERE sub_id = ? AND user_id = ?",
                (status, datetime.utcnow().isoformat(), sub_id, user_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def delete_subscription(self, sub_id: str, user_id: str) -> bool:
        with self.get_connection() as conn:
            cur = conn.execute("DELETE FROM subscriptions WHERE sub_id = ? AND user_id = ?", (sub_id, user_id))
            conn.commit()
            return cur.rowcount > 0

    # ==================== Savings Goals Operations ====================

    def insert_goal(self, goal: SavingsGoal) -> bool:
        now = datetime.utcnow().isoformat()
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO savings_goals (
                    goal_id, user_id, name, category, target_amount, current_amount,
                    monthly_contribution, currency, target_date, priority, status,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    goal.goal_id, goal.user_id, goal.name, goal.category,
                    float(goal.target_amount), float(goal.current_amount),
                    float(goal.monthly_contribution), goal.currency,
                    goal.target_date.isoformat() if isinstance(goal.target_date, date) else goal.target_date,
                    goal.priority, goal.status, now, now,
                ),
            )
            conn.commit()
            return True

    def get_goals(self, user_id: str) -> List[SavingsGoal]:
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM savings_goals WHERE user_id = ? ORDER BY created_at DESC",
                (user_id,),
            ).fetchall()
            return [
                SavingsGoal(
                    goal_id=r["goal_id"],
                    user_id=r["user_id"],
                    name=r["name"],
                    category=r["category"] or "Savings",
                    target_amount=float(r["target_amount"]),
                    current_amount=float(r["current_amount"]),
                    monthly_contribution=float(r["monthly_contribution"] or 0.0),
                    currency=r["currency"] or "INR",
                    target_date=datetime.fromisoformat(r["target_date"]).date() if r["target_date"] else None,
                    priority=r["priority"] or "medium",
                    status=r["status"] or "active",
                    created_at=datetime.fromisoformat(r["created_at"]) if r["created_at"] else None,
                    updated_at=datetime.fromisoformat(r["updated_at"]) if r["updated_at"] else None,
                )
                for r in rows
            ]

    def update_goal(self, goal_id: str, user_id: str, **fields) -> Optional[SavingsGoal]:
        allowed = {"name", "category", "target_amount", "current_amount", "monthly_contribution", "target_date", "priority", "status"}
        updates = ["updated_at = ?"]
        params: List[Any] = [datetime.utcnow().isoformat()]
        for k, v in fields.items():
            if k in allowed and v is not None:
                updates.append(f"{k} = ?")
                if k == "target_date" and isinstance(v, date):
                    params.append(v.isoformat())
                else:
                    params.append(v)
        params.extend([goal_id, user_id])
        with self.get_connection() as conn:
            cur = conn.execute(
                f"UPDATE savings_goals SET {', '.join(updates)} WHERE goal_id = ? AND user_id = ?",
                params,
            )
            conn.commit()
            if cur.rowcount == 0:
                return None
        goals = [g for g in self.get_goals(user_id) if g.goal_id == goal_id]
        return goals[0] if goals else None

    def delete_goal(self, goal_id: str, user_id: str) -> bool:
        with self.get_connection() as conn:
            cur = conn.execute("DELETE FROM savings_goals WHERE goal_id = ? AND user_id = ?", (goal_id, user_id))
            conn.commit()
            return cur.rowcount > 0

    # ==================== Linked Accounts & UPI/Bank Webhook Operations ====================

    def create_linked_account(
        self,
        user_id: str,
        account_name: str,
        account_type: str,
        institution: Optional[str] = None,
        masked_number: Optional[str] = None,
        upi_vpa: Optional[str] = None,
        balance: float = 0.0,
        currency: str = "INR",
    ) -> Tuple[LinkedAccount, str]:
        """
        Register a bank account, UPI VPA, card, investment, or loan.
        Returns (LinkedAccount, plain_webhook_secret) — secret is shown once and stored encrypted + hashed.
        """
        account_id = str(uuid.uuid4())
        webhook_secret = f"whsec_{secrets.token_urlsafe(32)}"
        now = datetime.utcnow().isoformat()
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO linked_accounts (
                    account_id, user_id, account_name, account_type, institution,
                    masked_number, upi_vpa_encrypted, webhook_secret_encrypted,
                    webhook_secret_hash, currency, balance, is_active, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    account_id,
                    user_id,
                    account_name.strip(),
                    account_type,
                    institution,
                    masked_number,
                    self.encryptor.encrypt(upi_vpa) if upi_vpa else None,
                    self.encryptor.encrypt(webhook_secret),
                    sha256_hex(webhook_secret),
                    currency,
                    float(balance),
                    now,
                    now,
                ),
            )
            conn.commit()
        account = self.get_linked_account(account_id, user_id)
        return account, webhook_secret

    def get_linked_accounts(self, user_id: str) -> List[LinkedAccount]:
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM linked_accounts WHERE user_id = ? ORDER BY created_at DESC",
                (user_id,),
            ).fetchall()
            return [
                LinkedAccount(
                    account_id=r["account_id"],
                    user_id=r["user_id"],
                    account_name=r["account_name"],
                    account_type=r["account_type"],
                    institution=r["institution"],
                    masked_number=r["masked_number"],
                    upi_vpa=self.encryptor.decrypt(r["upi_vpa_encrypted"]),
                    currency=r["currency"] or "INR",
                    balance=float(r["balance"] or 0.0),
                    is_active=bool(r["is_active"]),
                    last_synced_at=datetime.fromisoformat(r["last_synced_at"]) if r["last_synced_at"] else None,
                    created_at=datetime.fromisoformat(r["created_at"]) if r["created_at"] else None,
                    updated_at=datetime.fromisoformat(r["updated_at"]) if r["updated_at"] else None,
                )
                for r in rows
            ]

    def get_linked_account(self, account_id: str, user_id: str) -> Optional[LinkedAccount]:
        accounts = [a for a in self.get_linked_accounts(user_id) if a.account_id == account_id]
        return accounts[0] if accounts else None

    def get_linked_account_webhook_secret(self, account_id: str) -> Optional[Dict[str, Any]]:
        """Internal lookup for inbound bank/UPI webhook HMAC verification."""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT account_id, user_id, webhook_secret_encrypted, currency, is_active FROM linked_accounts WHERE account_id = ?",
                (account_id,),
            ).fetchone()
            if not row or not row["is_active"]:
                return None
            return {
                "account_id": row["account_id"],
                "user_id": row["user_id"],
                "secret": self.encryptor.decrypt(row["webhook_secret_encrypted"]),
                "currency": row["currency"] or "INR",
            }

    def update_linked_account_balance(self, account_id: str, user_id: str, balance: float) -> bool:
        now = datetime.utcnow().isoformat()
        with self.get_connection() as conn:
            cur = conn.execute(
                "UPDATE linked_accounts SET balance = ?, last_synced_at = ?, updated_at = ? WHERE account_id = ? AND user_id = ?",
                (float(balance), now, now, account_id, user_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def adjust_account_balance_delta(self, account_id: str, user_id: str, delta: float) -> bool:
        now = datetime.utcnow().isoformat()
        with self.get_connection() as conn:
            cur = conn.execute(
                "UPDATE linked_accounts SET balance = balance + ?, last_synced_at = ?, updated_at = ? WHERE account_id = ? AND user_id = ?",
                (float(delta), now, now, account_id, user_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def delete_linked_account(self, account_id: str, user_id: str) -> bool:
        with self.get_connection() as conn:
            cur = conn.execute("DELETE FROM linked_accounts WHERE account_id = ? AND user_id = ?", (account_id, user_id))
            conn.commit()
            return cur.rowcount > 0

    def record_webhook_event_if_new(
        self,
        user_id: str,
        account_id: Optional[str],
        provider: str,
        idempotency_key: str,
        payload_hash: str,
    ) -> Optional[str]:
        """Atomically insert webhook event for idempotency. Returns event_id if new, None if duplicate."""
        event_id = str(uuid.uuid4())
        with self.get_connection() as conn:
            try:
                conn.execute(
                    """
                    INSERT INTO webhook_events (
                        event_id, user_id, account_id, provider, idempotency_key, payload_hash, status, received_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'processing', ?)
                    """,
                    (event_id, user_id, account_id, provider, idempotency_key, payload_hash, datetime.utcnow().isoformat()),
                )
                conn.commit()
                return event_id
            except sqlite3.IntegrityError:
                return None

    def finalize_webhook_event(
        self,
        event_id: str,
        status: str,
        transaction_hash: Optional[str] = None,
        error_message: Optional[str] = None,
    ):
        with self.get_connection() as conn:
            conn.execute(
                """
                UPDATE webhook_events
                SET status = ?, transaction_hash = ?, error_message = ?, processed_at = ?
                WHERE event_id = ?
                """,
                (status, transaction_hash, error_message, datetime.utcnow().isoformat(), event_id),
            )
            conn.commit()

    def get_webhook_events(self, user_id: str, limit: int = 30) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM webhook_events WHERE user_id = ? ORDER BY received_at DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    # ==================== Analytics Queries (Tenant-Isolated & Aggregated Properly) ====================

    def get_monthly_spending(
        self,
        user_id: str,
        months: int = 12,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> List[Dict[str, Any]]:
        """Aggregate spending and income cleanly per month across ALL uploads for this user."""
        query = """
            SELECT
                strftime('%Y-%m', t.date) as month,
                SUM(CASE WHEN t.transaction_type = 'debit' THEN t.amount ELSE 0 END) as total_spending,
                SUM(CASE WHEN t.transaction_type = 'credit' THEN t.amount ELSE 0 END) as total_income,
                COUNT(*) as transaction_count,
                COUNT(DISTINCT t.category) as category_count
            FROM transactions t
            LEFT JOIN uploads u ON t.upload_id = u.upload_id
            WHERE COALESCE(t.user_id, u.user_id) = ?
              AND (t.duplicate_flag = FALSE OR t.duplicate_flag = 0)
        """
        params: List[Any] = [user_id]
        if start_date:
            query += " AND t.date >= ?"
            params.append(start_date.isoformat())
        if end_date:
            query += " AND t.date <= ?"
            params.append(end_date.isoformat())
        query += " GROUP BY strftime('%Y-%m', t.date) ORDER BY month DESC LIMIT ?"
        params.append(int(months))

        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def get_category_spending(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT 
                COALESCE(t.category, 'Other') as category,
                SUM(t.amount) as total_amount,
                COUNT(*) as transaction_count,
                AVG(t.amount) as avg_amount
            FROM transactions t
            LEFT JOIN uploads u ON t.upload_id = u.upload_id
            WHERE COALESCE(t.user_id, u.user_id) = ?
              AND t.transaction_type = 'debit'
              AND (t.duplicate_flag = FALSE OR t.duplicate_flag = 0)
        """
        params: List[Any] = [user_id]
        if start_date:
            query += " AND t.date >= ?"
            params.append(start_date.isoformat())
        if end_date:
            query += " AND t.date <= ?"
            params.append(end_date.isoformat())
        query += " GROUP BY COALESCE(t.category, 'Other') ORDER BY total_amount DESC"

        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def get_total_spending(
        self,
        user_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        query = """
            SELECT 
                COALESCE(SUM(CASE WHEN t.transaction_type = 'debit' THEN t.amount ELSE 0 END), 0) as total_spending,
                COALESCE(SUM(CASE WHEN t.transaction_type = 'credit' THEN t.amount ELSE 0 END), 0) as total_income,
                COUNT(*) as transaction_count
            FROM transactions t
            LEFT JOIN uploads u ON t.upload_id = u.upload_id
            WHERE COALESCE(t.user_id, u.user_id) = ?
              AND (t.duplicate_flag = FALSE OR t.duplicate_flag = 0)
        """
        params: List[Any] = [user_id]
        if start_date:
            query += " AND t.date >= ?"
            params.append(start_date.isoformat())
        if end_date:
            query += " AND t.date <= ?"
            params.append(end_date.isoformat())

        with self.get_connection() as conn:
            row = conn.execute(query, params).fetchone()
            return {
                'total_spending': float(row['total_spending'] or 0),
                'total_income': float(row['total_income'] or 0),
                'transaction_count': int(row['transaction_count'] or 0),
            }

    # ==================== Chat, Audit & Preferences ====================

    def insert_chat_message(self, message: ChatMessage) -> bool:
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO chat_history (
                    message_id, user_id, session_id, role, content, timestamp, context, intent, confidence
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message.message_id,
                    message.user_id,
                    message.session_id,
                    message.role,
                    message.content,
                    datetime.utcnow().isoformat(),
                    json.dumps(message.context) if message.context else None,
                    message.intent,
                    message.confidence,
                ),
            )
            conn.commit()
            return True

    def get_chat_history(self, user_id: str, session_id: Optional[str] = None, limit: int = 50) -> List[ChatMessage]:
        query = "SELECT * FROM chat_history WHERE user_id = ?"
        params: List[Any] = [user_id]
        if session_id:
            query += " AND session_id = ?"
            params.append(session_id)
        query += " ORDER BY timestamp ASC LIMIT ?"
        params.append(limit)
        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [
                ChatMessage(
                    message_id=r["message_id"],
                    user_id=r["user_id"],
                    session_id=r["session_id"],
                    role=r["role"],
                    content=r["content"],
                    timestamp=datetime.fromisoformat(r["timestamp"]) if r["timestamp"] else None,
                    context=json.loads(r["context"]) if r["context"] else None,
                    intent=r["intent"],
                    confidence=r["confidence"],
                )
                for r in rows
            ]

    def log_event(self, log: AuditLog) -> bool:
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (
                    log_id, event_type, entity_type, entity_id, user_id, timestamp, details, ip_address, user_agent
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    log.log_id or str(uuid.uuid4()),
                    log.event_type,
                    log.entity_type,
                    log.entity_id,
                    log.user_id,
                    datetime.utcnow().isoformat(),
                    json.dumps(log.details) if log.details else None,
                    log.ip_address,
                    log.user_agent,
                ),
            )
            conn.commit()
            return True

    def get_audit_logs(self, user_id: str, event_type: Optional[str] = None, limit: int = 100) -> List[AuditLog]:
        query = "SELECT * FROM audit_logs WHERE user_id = ?"
        params: List[Any] = [user_id]
        if event_type:
            query += " AND event_type = ?"
            params.append(event_type)
        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)
        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [
                AuditLog(
                    log_id=r["log_id"],
                    event_type=r["event_type"],
                    entity_type=r["entity_type"],
                    entity_id=r["entity_id"],
                    user_id=r["user_id"],
                    timestamp=datetime.fromisoformat(r["timestamp"]) if r["timestamp"] else None,
                    details=json.loads(r["details"]) if r["details"] else None,
                    ip_address=r["ip_address"],
                    user_agent=r["user_agent"],
                )
                for r in rows
            ]

    def get_preference(self, user_id: str, key: str) -> Optional[str]:
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT pref_value FROM preferences WHERE user_id = ? AND pref_key = ?",
                (user_id, key),
            ).fetchone()
            return row["pref_value"] if row else None

    def set_preference(self, user_id: str, key: str, value: str) -> bool:
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO preferences (pref_id, user_id, pref_key, pref_value, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, pref_key) DO UPDATE SET
                    pref_value = excluded.pref_value,
                    updated_at = excluded.updated_at
                """,
                (str(uuid.uuid4()), user_id, key, value, datetime.utcnow().isoformat()),
            )
            conn.commit()
            return True

    def clear_user_account_data(self, user_id: str) -> bool:
        """Safely delete all financial data owned by user_id without touching login credentials."""
        with self.get_connection() as conn:
            try:
                conn.execute(
                    "DELETE FROM vector_index WHERE transaction_hash IN (SELECT transaction_hash FROM transactions WHERE user_id = ?)",
                    (user_id,),
                )
                conn.execute(
                    "DELETE FROM transaction_versions WHERE transaction_hash IN (SELECT transaction_hash FROM transactions WHERE user_id = ?)",
                    (user_id,),
                )
                conn.execute("DELETE FROM transactions WHERE user_id = ?", (user_id,))
                conn.execute("DELETE FROM uploads WHERE user_id = ?", (user_id,))
                conn.execute("DELETE FROM budgets WHERE user_id = ?", (user_id,))
                conn.execute("DELETE FROM subscriptions WHERE user_id = ?", (user_id,))
                conn.execute("DELETE FROM savings_goals WHERE user_id = ?", (user_id,))
                conn.execute("DELETE FROM linked_accounts WHERE user_id = ?", (user_id,))
                conn.execute("DELETE FROM webhook_events WHERE user_id = ?", (user_id,))
                conn.execute("DELETE FROM net_worth_snapshots WHERE user_id = ?", (user_id,))
                conn.execute("DELETE FROM financial_metrics WHERE user_id = ?", (user_id,))
                conn.execute("DELETE FROM chat_history WHERE user_id = ?", (user_id,))
                conn.commit()
                return True
            except Exception as e:
                print(f"Error clearing user account data: {e}")
                conn.rollback()
                return False


_db_manager_instance: Optional[DatabaseManager] = None


def get_db_manager(db_path: Optional[str] = None) -> DatabaseManager:
    global _db_manager_instance
    if _db_manager_instance is None:
        if db_path is None:
            from config.config import get_config
            db_path = get_config().get_database_path()
        _db_manager_instance = DatabaseManager(db_path)
    return _db_manager_instance
