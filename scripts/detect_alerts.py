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


def duplicate_close_reason(reason: str | None) -> str:
    suffix = " [auto-closed duplicate open alert]"
    if reason and suffix not in reason:
        return f"{reason}{suffix}"
    return reason or "Auto-closed duplicate open alert."


def normalize_open_alert_duplicates(conn: sqlite3.Connection) -> int:
    duplicate_rows = conn.execute(
        """
        SELECT id
        FROM (
            SELECT
                id,
                ROW_NUMBER() OVER (
                    PARTITION BY company_id, alert_type
                    ORDER BY
                        CASE severity
                            WHEN 'high' THEN 1
                            WHEN 'medium' THEN 2
                            WHEN 'low' THEN 3
                            ELSE 4
                        END,
                        detected_at DESC,
                        id DESC
                ) AS rn
            FROM alerts
            WHERE status = 'open'
        )
        WHERE rn > 1
        """
    ).fetchall()

    for (alert_id,) in duplicate_rows:
        current_reason = conn.execute(
            "SELECT reason FROM alerts WHERE id = ?",
            (alert_id,),
        ).fetchone()[0]
        conn.execute(
            """
            UPDATE alerts
            SET status = 'closed',
                reason = ?
            WHERE id = ?
            """,
            (duplicate_close_reason(current_reason), alert_id),
        )

    return len(duplicate_rows)


def find_open_alert(
    conn: sqlite3.Connection,
    company_id: int,
    alert_type: str,
):
    row = conn.execute(
        """
        SELECT id
        FROM alerts
        WHERE company_id = ?
          AND alert_type = ?
          AND status = 'open'
        ORDER BY
            CASE severity
                WHEN 'high' THEN 1
                WHEN 'medium' THEN 2
                WHEN 'low' THEN 3
                ELSE 4
            END,
            detected_at DESC,
            id DESC
        LIMIT 1
        """,
        (company_id, alert_type),
    ).fetchone()
    return int(row[0]) if row is not None else None


def upsert_open_alert(
    conn: sqlite3.Connection,
    *,
    company_id: int,
    company_name: str,
    alert_type: str,
    severity: str,
    reason: str,
    score: float,
    detected_at: str,
    status: str,
) -> str:
    open_alert_id = find_open_alert(conn, company_id, alert_type)
    if open_alert_id is None:
        conn.execute(
            """
            INSERT INTO alerts (
                company_id, alert_type, severity, reason, score, detected_at, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (company_id, alert_type, severity, reason, score, detected_at, status),
        )
        print(
            f"{alert_type} inserted for {company_name}: severity={severity}, score={score}"
        )
        return "inserted"

    conn.execute(
        """
        UPDATE alerts
        SET severity = ?,
            reason = ?,
            score = ?,
            detected_at = ?,
            status = ?
        WHERE id = ?
        """,
        (severity, reason, score, detected_at, status, open_alert_id),
    )
    print(
        f"{alert_type} updated for {company_name}: severity={severity}, score={score}"
    )
    return "updated"


def insert_job_drop_alerts(conn: sqlite3.Connection, status: str, detected_day: str) -> tuple[int, int]:
    inserted = 0
    updated = 0
    for company_id, company_name, recent_count, prior_count, score in conn.execute(JOB_DROP_SQL):
        if score is None:
            continue
        severity = severity_for_job_drop(float(score))
        result = upsert_open_alert(
            conn,
            company_id=company_id,
            company_name=company_name,
            alert_type="JOB_DROP",
            severity=severity,
            reason=f"Auto-detected: 최근 7일 채용공고 {recent_count}건, 직전 3주 환산 평균 대비 감소",
            score=float(score),
            detected_at=f"{detected_day} 09:00:00",
            status=status,
        )
        if result == "inserted":
            inserted += 1
        else:
            updated += 1
    return inserted, updated


def insert_news_spike_alerts(conn: sqlite3.Connection, status: str, detected_day: str) -> tuple[int, int]:
    inserted = 0
    updated = 0
    for company_id, company_name, recent_score, prior_score, score in conn.execute(NEWS_SPIKE_SQL):
        if score is None:
            continue
        severity = severity_for_news_spike(float(score))
        result = upsert_open_alert(
            conn,
            company_id=company_id,
            company_name=company_name,
            alert_type="LEGAL_NEWS_SPIKE",
            severity=severity,
            reason=f"Auto-detected: 최근 3일 법적 뉴스 점수 {recent_score}, 직전 2주 평균 대비 급증",
            score=float(score),
            detected_at=f"{detected_day} 10:00:00",
            status=status,
        )
        if result == "inserted":
            inserted += 1
        else:
            updated += 1
    return inserted, updated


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
        normalized_alerts = normalize_open_alert_duplicates(conn)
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
        job_inserted, job_updated = insert_job_drop_alerts(conn, args.status, detected_day)
        news_inserted, news_updated = insert_news_spike_alerts(conn, args.status, detected_day)
        conn.commit()
    finally:
        conn.close()

    print(
        "Alert sync completed: "
        f"normalized={normalized_alerts}, "
        f"job_inserted={job_inserted}, job_updated={job_updated}, "
        f"news_inserted={news_inserted}, news_updated={news_updated}"
    )


if __name__ == "__main__":
    main()
