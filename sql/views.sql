DROP VIEW IF EXISTS job_daily_counts_v;
CREATE VIEW job_daily_counts_v AS
SELECT
    mt.company_id,
    mt.company_name,
    DATE(COALESCE(rj.posted_at, rj.collected_at)) AS event_date,
    COUNT(*) AS job_count
FROM raw_jobs AS rj
JOIN monitor_targets AS mt
    ON mt.company_id = rj.company_id
GROUP BY
    mt.company_id,
    mt.company_name,
    DATE(COALESCE(rj.posted_at, rj.collected_at));

DROP VIEW IF EXISTS news_daily_scores_v;
CREATE VIEW news_daily_scores_v AS
SELECT
    mt.company_id,
    mt.company_name,
    DATE(COALESCE(rn.pub_date, rn.collected_at)) AS event_date,
    COUNT(*) AS news_count,
    SUM(rn.legal_score) AS legal_score_sum
FROM raw_news AS rn
JOIN monitor_targets AS mt
    ON mt.company_id = rn.company_id
GROUP BY
    mt.company_id,
    mt.company_name,
    DATE(COALESCE(rn.pub_date, rn.collected_at));

DROP VIEW IF EXISTS alert_summary_v;
CREATE VIEW alert_summary_v AS
SELECT
    a.id AS alert_id,
    mt.company_name,
    a.alert_type,
    a.severity,
    a.reason,
    a.score,
    a.detected_at,
    a.status
FROM alerts AS a
JOIN monitor_targets AS mt
    ON mt.company_id = a.company_id;
