-- AI Personal Finance Manager - Hardened Multi-Tenant Database Schema
-- SQLite Compatible (WAL mode enabled at connection level)
-- Version: 2.0

PRAGMA foreign_keys = ON;

-- ============================================
-- AUTHENTICATION & SESSIONS
-- ============================================

CREATE TABLE IF NOT EXISTS users (
    user_id VARCHAR(36) PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(255),
    full_name VARCHAR(120),
    password_hash VARCHAR(255) NOT NULL,
    salt VARCHAR(64) NOT NULL,
    password_iterations INTEGER DEFAULT 600000,
    role VARCHAR(30) DEFAULT 'user',
    token_version INTEGER DEFAULT 1,
    failed_attempts INTEGER DEFAULT 0,
    locked_until TIMESTAMP,
    last_login TIMESTAMP,
    preferred_currency VARCHAR(3) DEFAULT 'INR',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS user_sessions (
    session_id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    refresh_token_hash VARCHAR(64) UNIQUE NOT NULL,
    user_agent TEXT,
    ip_address VARCHAR(45),
    expires_at TIMESTAMP NOT NULL,
    revoked_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- ============================================
-- LINKED ACCOUNTS, UPI & BANK SYNC
-- ============================================

CREATE TABLE IF NOT EXISTS linked_accounts (
    account_id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    account_name VARCHAR(120) NOT NULL,
    account_type VARCHAR(30) NOT NULL, -- bank, upi, credit_card, wallet, investment, loan, cash
    institution VARCHAR(120),
    masked_number VARCHAR(32),
    upi_vpa_encrypted TEXT,
    webhook_secret_encrypted TEXT,
    webhook_secret_hash VARCHAR(64),
    currency VARCHAR(3) DEFAULT 'INR',
    balance DECIMAL(14, 2) DEFAULT 0.00,
    is_active BOOLEAN DEFAULT TRUE,
    last_synced_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS webhook_events (
    event_id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    account_id VARCHAR(36),
    provider VARCHAR(50) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    payload_hash VARCHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL, -- processed, ignored, failed
    transaction_hash VARCHAR(64),
    error_message TEXT,
    received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP,
    UNIQUE(user_id, idempotency_key),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- ============================================
-- CORE INGESTION & TRANSACTIONS
-- ============================================

CREATE TABLE IF NOT EXISTS files (
    file_hash VARCHAR(64) PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    file_size INTEGER NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS uploads (
    upload_id VARCHAR(36) PRIMARY KEY,
    file_hash VARCHAR(64) NOT NULL,
    user_id VARCHAR(36) NOT NULL,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(20) DEFAULT 'pending',
    error_message TEXT,
    record_count INTEGER,
    FOREIGN KEY (file_hash) REFERENCES files(file_hash)
);

CREATE TABLE IF NOT EXISTS transactions (
    transaction_hash VARCHAR(64) PRIMARY KEY,
    upload_id VARCHAR(36) NOT NULL,
    file_hash VARCHAR(64) NOT NULL,
    user_id VARCHAR(36),
    row_number INTEGER NOT NULL,

    -- Transaction data
    date DATE NOT NULL,
    description TEXT NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    currency VARCHAR(3) DEFAULT 'INR',
    transaction_type VARCHAR(20) DEFAULT 'debit',

    -- Enriched data
    category VARCHAR(50),
    merchant VARCHAR(100),
    category_confidence DECIMAL(3, 2),

    -- Source & Payment Rail metadata (UPI / Bank / CSV / Manual)
    source_type VARCHAR(30) DEFAULT 'csv_upload',
    account_id VARCHAR(36),
    payment_rail VARCHAR(30) DEFAULT 'OTHER',
    upi_vpa VARCHAR(120),
    external_tx_id VARCHAR(128),
    notes TEXT,

    -- Duplicate detection
    duplicate_flag BOOLEAN DEFAULT FALSE,
    similarity_score DECIMAL(3, 2),
    duplicate_group_id VARCHAR(64),

    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (upload_id) REFERENCES uploads(upload_id),
    FOREIGN KEY (file_hash) REFERENCES files(file_hash)
);

CREATE TABLE IF NOT EXISTS transaction_versions (
    version_id VARCHAR(36) PRIMARY KEY,
    transaction_hash VARCHAR(64) NOT NULL,
    version_number INTEGER NOT NULL,
    category VARCHAR(50),
    description TEXT,
    amount DECIMAL(12, 2),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_by VARCHAR(36),
    change_reason TEXT,
    FOREIGN KEY (transaction_hash) REFERENCES transactions(transaction_hash)
);

-- ============================================
-- BUDGETS, GOALS, SUBSCRIPTIONS & NET WORTH
-- ============================================

CREATE TABLE IF NOT EXISTS budgets (
    budget_id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    category VARCHAR(50) NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    currency VARCHAR(3) DEFAULT 'INR',
    period VARCHAR(20) DEFAULT 'monthly',
    start_date DATE NOT NULL,
    end_date DATE,
    alert_threshold DECIMAL(3, 2) DEFAULT 0.8,
    is_active BOOLEAN DEFAULT TRUE,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS subscriptions (
    sub_id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    merchant VARCHAR(100) NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    currency VARCHAR(3) DEFAULT 'INR',
    frequency VARCHAR(20) NOT NULL,
    last_charged DATE NOT NULL,
    next_expected DATE,
    confidence DECIMAL(3, 2) NOT NULL,
    status VARCHAR(20) DEFAULT 'active',
    category VARCHAR(50) DEFAULT 'Subscriptions',
    auto_detected BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS savings_goals (
    goal_id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    name VARCHAR(120) NOT NULL,
    category VARCHAR(50) DEFAULT 'Savings',
    target_amount DECIMAL(14, 2) NOT NULL,
    current_amount DECIMAL(14, 2) DEFAULT 0.00,
    monthly_contribution DECIMAL(12, 2) DEFAULT 0.00,
    currency VARCHAR(3) DEFAULT 'INR',
    target_date DATE,
    priority VARCHAR(20) DEFAULT 'medium',
    status VARCHAR(20) DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS net_worth_snapshots (
    snapshot_id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    snapshot_date DATE NOT NULL,
    total_assets DECIMAL(14, 2) NOT NULL,
    total_liabilities DECIMAL(14, 2) NOT NULL,
    net_worth DECIMAL(14, 2) NOT NULL,
    breakdown_json TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- ============================================
-- ANALYTICS, AI & AUDIT
-- ============================================

CREATE TABLE IF NOT EXISTS financial_metrics (
    metric_id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    metric_type VARCHAR(50) NOT NULL,
    metric_value DECIMAL(12, 4) NOT NULL,
    currency VARCHAR(3),
    period VARCHAR(20),
    period_start DATE,
    period_end DATE,
    calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata TEXT
);

CREATE TABLE IF NOT EXISTS vector_index (
    vector_id VARCHAR(36) PRIMARY KEY,
    transaction_hash VARCHAR(64) NOT NULL,
    embedding BLOB NOT NULL,
    text_content TEXT NOT NULL,
    metadata TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (transaction_hash) REFERENCES transactions(transaction_hash)
);

CREATE TABLE IF NOT EXISTS chat_history (
    message_id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    session_id VARCHAR(36) NOT NULL,
    role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    context TEXT,
    intent VARCHAR(50),
    confidence DECIMAL(3, 2)
);

CREATE TABLE IF NOT EXISTS audit_logs (
    log_id VARCHAR(36) PRIMARY KEY,
    event_type VARCHAR(50) NOT NULL,
    entity_type VARCHAR(50),
    entity_id VARCHAR(64),
    user_id VARCHAR(36),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    details TEXT,
    ip_address VARCHAR(45),
    user_agent TEXT
);

CREATE TABLE IF NOT EXISTS preferences (
    pref_id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    pref_key VARCHAR(100) NOT NULL,
    pref_value TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, pref_key)
);

-- ============================================
-- INDEXES
-- ============================================

CREATE INDEX IF NOT EXISTS idx_sessions_user ON user_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_hash ON user_sessions(refresh_token_hash);
CREATE INDEX IF NOT EXISTS idx_accounts_user ON linked_accounts(user_id);
CREATE INDEX IF NOT EXISTS idx_webhook_user_idem ON webhook_events(user_id, idempotency_key);
CREATE INDEX IF NOT EXISTS idx_uploads_user_id ON uploads(user_id);
CREATE INDEX IF NOT EXISTS idx_transactions_upload_id ON transactions(upload_id);
CREATE INDEX IF NOT EXISTS idx_transactions_user_id ON transactions(user_id);
CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date);
CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions(category);
CREATE INDEX IF NOT EXISTS idx_transactions_merchant ON transactions(merchant);
CREATE INDEX IF NOT EXISTS idx_transactions_duplicate ON transactions(duplicate_flag);
CREATE INDEX IF NOT EXISTS idx_transactions_user_date ON transactions(user_id, date);
CREATE INDEX IF NOT EXISTS idx_versions_transaction ON transaction_versions(transaction_hash);
CREATE INDEX IF NOT EXISTS idx_budgets_user_id ON budgets(user_id);
CREATE INDEX IF NOT EXISTS idx_subs_user_id ON subscriptions(user_id);
CREATE INDEX IF NOT EXISTS idx_goals_user_id ON savings_goals(user_id);
CREATE INDEX IF NOT EXISTS idx_networth_user_date ON net_worth_snapshots(user_id, snapshot_date);
CREATE INDEX IF NOT EXISTS idx_chat_user_id ON chat_history(user_id, session_id);
CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_logs(user_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_prefs_user_key ON preferences(user_id, pref_key);

-- ============================================
-- STRICT MULTI-TENANT VIEWS
-- ============================================

DROP VIEW IF EXISTS budget_status;
CREATE VIEW budget_status AS
SELECT 
    b.budget_id,
    b.user_id,
    b.category,
    b.amount as budget_amount,
    b.period,
    COALESCE(SUM(t.amount), 0) as spent_amount,
    CASE 
        WHEN b.amount > 0 THEN (COALESCE(SUM(t.amount), 0) / b.amount * 100)
        ELSE 0
    END as utilization_pct,
    CASE 
        WHEN COALESCE(SUM(t.amount), 0) >= b.amount THEN 'exceeded'
        WHEN COALESCE(SUM(t.amount), 0) >= b.amount * b.alert_threshold THEN 'warning'
        ELSE 'ok'
    END as status
FROM budgets b
LEFT JOIN transactions t ON LOWER(b.category) = LOWER(t.category)
    AND t.user_id = b.user_id
    AND t.date >= b.start_date
    AND (b.end_date IS NULL OR t.date <= b.end_date)
    AND (t.duplicate_flag = FALSE OR t.duplicate_flag = 0)
    AND t.transaction_type = 'debit'
WHERE b.is_active = TRUE
GROUP BY b.budget_id, b.user_id, b.category, b.amount, b.period, b.alert_threshold;

DROP VIEW IF EXISTS monthly_spending;
CREATE VIEW monthly_spending AS
SELECT 
    COALESCE(t.user_id, u.user_id) as user_id,
    t.upload_id,
    strftime('%Y-%m', t.date) as month,
    SUM(CASE WHEN t.transaction_type = 'debit' THEN t.amount ELSE 0 END) as total_spending,
    SUM(CASE WHEN t.transaction_type = 'credit' THEN t.amount ELSE 0 END) as total_income,
    COUNT(*) as transaction_count,
    COUNT(DISTINCT t.category) as category_count
FROM transactions t
LEFT JOIN uploads u ON t.upload_id = u.upload_id
WHERE t.duplicate_flag = FALSE OR t.duplicate_flag = 0
GROUP BY COALESCE(t.user_id, u.user_id), t.upload_id, strftime('%Y-%m', t.date);

-- ============================================
-- TRIGGERS
-- ============================================

CREATE TRIGGER IF NOT EXISTS update_transactions_timestamp 
AFTER UPDATE ON transactions
BEGIN
    UPDATE transactions SET updated_at = CURRENT_TIMESTAMP 
    WHERE transaction_hash = NEW.transaction_hash;
END;

CREATE TRIGGER IF NOT EXISTS update_budgets_timestamp 
AFTER UPDATE ON budgets
BEGIN
    UPDATE budgets SET updated_at = CURRENT_TIMESTAMP 
    WHERE budget_id = NEW.budget_id;
END;

CREATE TRIGGER IF NOT EXISTS update_subscriptions_timestamp 
AFTER UPDATE ON subscriptions
BEGIN
    UPDATE subscriptions SET updated_at = CURRENT_TIMESTAMP 
    WHERE sub_id = NEW.sub_id;
END;
