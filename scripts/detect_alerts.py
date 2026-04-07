from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "early_warning.db"


JOB_DROP_SQL = """
WITH latest_date AS (
    SELECT DATE(MAX(COALESCE(posted_at, collected_at))) AS anchor_date
    FROM raw_jobs
),
recent_jobs AS (
    SELECT
        company_id,
        COUNT(*) AS recent_count
    FROM raw_jobs, latest_date
    WHERE DATE(COALESCE(posted_at, collected_at))
        BETWEEN DATE(anchor_date, '-6 day') AND anchor_date
    GROUP BY company_id
),
prior_jobs AS (
    SELECT
        company_id,
        COUNT(*) AS prior_count
    FROM raw_jobs, latest_date
    WHERE DATE(COALESCE(posted_at, collected_at))
        BETWEEN DATE(anchor_date, '-27 day') AND DATE(anchor_date, '-7 day')
    GROUP BY company_id
)
SELECT
    mt.company_id,
    mt.company_name,
    COALESCE(rj.recent_count, 0) AS recent_count,
    COALESCE(pj.prior_count, 0) AS prior_count,
    ROUND(COALESCE(rj.recent_count, 0) / NULLIF(COALESCE(pj.prior_count, 0) / 3.0, 0), 2) AS score
FROM monitor_targets AS mt
LEFT JOIN recent_jobs AS rj
    ON mt.company_id = rj.company_id
LEFT JOIN prior_jobs AS pj
    ON mt.company_id = pj.company_id
WHERE mt.is_active = 1
  AND COALESCE(pj.prior_count, 0) >= 9
  AND COALESCE(rj.recent_count, 0) <= (COALESCE(pj.prior_count, 0) / 3.0) * 0.5
ORDER BY score ASC;
"""

NEWS_SPIKE_SQL = """
WITH latest_date AS (
    SELECT DATE(MAX(COALESCE(pub_date, collected_at))) AS anchor_date
    FROM raw_news
),
recent_news AS (
    SELECT
        company_id,
        SUM(legal_score) AS recent_score
    FROM raw_news, latest_date
    WHERE DATE(COALESCE(pub_date, collected_at))
        BETWEEN DATE(anchor_date, '-2 day') AND anchor_date
    GROUP BY company_id
),
prior_news AS (
    SELECT
        company_id,
        SUM(legal_score) AS prior_score
    FROM raw_news, latest_date
    WHERE DATE(COALESCE(pub_date, collected_at))
        BETWEEN DATE(anchor_date, '-16 day') AND DATE(anchor_date, '-3 day')
    GROUP BY company_id
)
SELECT
    mt.company_id,
    mt.company_name,
    COALESCE(rn.recent_score, 0) AS recent_score,
    COALESCE(pn.prior_score, 0) AS prior_score,
    ROUND(COALESCE(rn.recent_score, 0) / NULLIF(COALESCE(pn.prior_score, 0) / 14.0 * 3.0, 0), 2) AS score
FROM monitor_targets AS mt
LEFT JOIN recent_news AS rn
    ON mt.company_id = rn.company_id
LEFT JOIN prior_news AS pn
    ON mt.company_id = pn.company_id
WHERE mt.is_active = 1
  AND COALESCE(rn.recent_score, 0) >= 10
  AND COALESCE(pn.prior_score, 0) >= 6
  AND COALESCE(rn.recent_score, 0) >= (COALESCE(pn.prior_score, 0) / 14.0 * 3.0) * 2.0
ORDER BY score DESC;
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate sample alerts from raw data.")
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DB_PATH,
        help=f"SQLite database file path (default: {DB_PATH})",
    )
    parser.add_argument(
        "--status",
        default="open",
        help="Status value to use for inserted alerts (default: open).",
    )
    return parser.parse_args()


def severity_for_job_drop(score: float) -> str:
    if score <= 0.35:
        return "high"
    if score <= 0.55:
        return "medium"
    return "low"


def severity_for_news_spike(score: float) -> str:
    if score >= 3.0:
        return "high"
    if score >= 2.0:
        return "medium"
    return "low"


def has_existing_alert(
    conn: sqlite3.Connection,
    company_id: int,
    alert_type: str,
    detected_day: str,
) -> bool:
    row = conn.execute(
        """
        SELECT 1
        FROM alerts
        WHERE company_id = ?
          AND alert_type = ?
          AND DATE(detected_at) = DATE(?)
        LIMIT 1
        """,
        (company_id, alert_type, detected_day),
    ).fetchone()
    return row is not None


def insert_job_drop_alerts(conn: sqlite3.Connection, status: str, detected_day: str) -> int:
    inserted = 0
    for company_id, company_name, recent_count, prior_count, score in conn.execute(JOB_DROP_SQL):
        if score is None or has_existing_alert(conn, company_id, "JOB_DROP", detected_day):
            continue
        severity = severity_for_job_drop(float(score))
        conn.execute(
            """
            INSERT INTO alerts (
                company_id, alert_type, severity, reason, score, detected_at, status
            ) VALUES (?, 'JOB_DROP', ?, ?, ?, ?, ?)
            """,
            (
                company_id,
                severity,
                f"Auto-detected: 최근 7일 채용공고 {recent_count}건, 직전 3주 환산 평균 대비 감소",
                float(score),
                f"{detected_day} 09:00:00",
                status,
            ),
        )
        inserted += 1
        print(
            f"JOB_DROP inserted for {company_name}: recent={recent_count}, prior={prior_count}, score={score}"
        )
    return inserted


def insert_news_spike_alerts(conn: sqlite3.Connection, status: str, detected_day: str) -> int:
    inserted = 0
    for company_id, company_name, recent_score, prior_score, score in conn.execute(NEWS_SPIKE_SQL):
        if score is None or has_existing_alert(conn, company_id, "LEGAL_NEWS_SPIKE", detected_day):
            continue
        severity = severity_for_news_spike(float(score))
        conn.execute(
            """
            INSERT INTO alerts (
                company_id, alert_type, severity, reason, score, detected_at, status
            ) VALUES (?, 'LEGAL_NEWS_SPIKE', ?, ?, ?, ?, ?)
            """,
            (
                company_id,
                severity,
                f"Auto-detected: 최근 3일 법적 뉴스 점수 {recent_score}, 직전 2주 평균 대비 급증",
                float(score),
                f"{detected_day} 10:00:00",
                status,
            ),
        )
        inserted += 1
        print(
            f"LEGAL_NEWS_SPIKE inserted for {company_name}: recent={recent_score}, prior={prior_score}, score={score}"
        )
    return inserted


def main() -> None:
    args = parse_args()
    db_path = args.db_path.resolve()

    if not db_path.exists():
        raise FileNotFoundError(
            f"Database file not found at {db_path}. Run scripts/init_db.py and scripts/seed_data.py first."
        )

    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        detected_day = conn.execute(
            """
            SELECT COALESCE(
                MAX(DATE(detected_value)),
                DATE('now')
            )
            FROM (
                SELECT COALESCE(posted_at, collected_at) AS detected_value FROM raw_jobs
                UNION ALL
                SELECT COALESCE(pub_date, collected_at) AS detected_value FROM raw_news
            )
            """
        ).fetchone()[0]
        job_alerts = insert_job_drop_alerts(conn, args.status, detected_day)
        news_alerts = insert_news_spike_alerts(conn, args.status, detected_day)
        conn.commit()
    finally:
        conn.close()

    print(f"Inserted {job_alerts} JOB_DROP alerts and {news_alerts} LEGAL_NEWS_SPIKE alerts.")


if __name__ == "__main__":
    main()
