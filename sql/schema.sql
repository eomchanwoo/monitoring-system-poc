PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS monitor_targets (
    company_id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_name TEXT NOT NULL UNIQUE,
    news_query TEXT,
    job_query TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL,
    source TEXT NOT NULL,
    posting_id TEXT,
    title TEXT,
    posted_at DATETIME,
    closed_at DATETIME,
    url TEXT,
    collected_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES monitor_targets(company_id)
);

CREATE TABLE IF NOT EXISTS raw_news (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL,
    source TEXT NOT NULL,
    title TEXT,
    description TEXT,
    link TEXT,
    pub_date DATETIME,
    keyword_hits TEXT,
    legal_score INTEGER NOT NULL DEFAULT 0,
    collected_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (company_id) REFERENCES monitor_targets(company_id)
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL,
    alert_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    reason TEXT,
    score REAL,
    detected_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'open',
    FOREIGN KEY (company_id) REFERENCES monitor_targets(company_id)
);

CREATE INDEX IF NOT EXISTS idx_monitor_targets_active
    ON monitor_targets(is_active);

CREATE INDEX IF NOT EXISTS idx_raw_jobs_company_posted_at
    ON raw_jobs(company_id, posted_at);

CREATE INDEX IF NOT EXISTS idx_raw_jobs_company_collected_at
    ON raw_jobs(company_id, collected_at);

CREATE INDEX IF NOT EXISTS idx_raw_news_company_pub_date
    ON raw_news(company_id, pub_date);

CREATE INDEX IF NOT EXISTS idx_raw_news_company_collected_at
    ON raw_news(company_id, collected_at);

CREATE INDEX IF NOT EXISTS idx_alerts_company_detected_at
    ON alerts(company_id, detected_at);

CREATE INDEX IF NOT EXISTS idx_alerts_type_status
    ON alerts(alert_type, status);

CREATE UNIQUE INDEX IF NOT EXISTS uq_alerts_open_company_type
    ON alerts(company_id, alert_type)
    WHERE status = 'open';
