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
    mt.company_id,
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

DROP VIEW IF EXISTS job_detail_v;
CREATE VIEW job_detail_v AS
SELECT
    rj.id,
    mt.company_id,
    mt.company_name,
    rj.source,
    rj.posting_id,
    rj.title,
    rj.posted_at,
    rj.closed_at,
    rj.url,
    rj.collected_at
FROM raw_jobs AS rj
JOIN monitor_targets AS mt
    ON mt.company_id = rj.company_id;

DROP VIEW IF EXISTS news_detail_v;
CREATE VIEW news_detail_v AS
SELECT
    rn.id,
    mt.company_id,
    mt.company_name,
    rn.source,
    rn.title,
    rn.description,
    rn.link,
    rn.pub_date,
    rn.keyword_hits,
    rn.legal_score,
    rn.collected_at
FROM raw_news AS rn
JOIN monitor_targets AS mt
    ON mt.company_id = rn.company_id;

DROP VIEW IF EXISTS company_status_summary_v;
CREATE VIEW company_status_summary_v AS
WITH latest_job_date AS (
    SELECT DATE(MAX(COALESCE(posted_at, collected_at))) AS anchor_date
    FROM raw_jobs
),
job_stats AS (
    SELECT
        mt.company_id,
        COUNT(
            CASE
                WHEN DATE(COALESCE(rj.posted_at, rj.collected_at))
                    BETWEEN DATE(ljd.anchor_date, '-6 day') AND ljd.anchor_date
                THEN 1
            END
        ) AS job_recent_7d,
        COUNT(
            CASE
                WHEN DATE(COALESCE(rj.posted_at, rj.collected_at))
                    BETWEEN DATE(ljd.anchor_date, '-27 day') AND DATE(ljd.anchor_date, '-7 day')
                THEN 1
            END
        ) AS job_prior_21d
    FROM monitor_targets AS mt
    CROSS JOIN latest_job_date AS ljd
    LEFT JOIN raw_jobs AS rj
        ON rj.company_id = mt.company_id
    GROUP BY mt.company_id
),
latest_news_date AS (
    SELECT DATE(MAX(COALESCE(pub_date, collected_at))) AS anchor_date
    FROM raw_news
),
news_stats AS (
    SELECT
        mt.company_id,
        COALESCE(
            SUM(
                CASE
                    WHEN DATE(COALESCE(rn.pub_date, rn.collected_at))
                        BETWEEN DATE(lnd.anchor_date, '-2 day') AND lnd.anchor_date
                    THEN rn.legal_score
                END
            ),
            0
        ) AS legal_recent_3d_score,
        COALESCE(
            SUM(
                CASE
                    WHEN DATE(COALESCE(rn.pub_date, rn.collected_at))
                        BETWEEN DATE(lnd.anchor_date, '-16 day') AND DATE(lnd.anchor_date, '-3 day')
                    THEN rn.legal_score
                END
            ),
            0
        ) AS legal_prior_14d_score
    FROM monitor_targets AS mt
    CROSS JOIN latest_news_date AS lnd
    LEFT JOIN raw_news AS rn
        ON rn.company_id = mt.company_id
    GROUP BY mt.company_id
),
open_alerts_ranked AS (
    SELECT
        a.company_id,
        a.alert_type,
        a.severity,
        a.reason,
        a.score,
        a.detected_at,
        COUNT(*) OVER (PARTITION BY a.company_id) AS open_alert_count,
        ROW_NUMBER() OVER (
            PARTITION BY a.company_id
            ORDER BY
                CASE a.severity
                    WHEN 'high' THEN 1
                    WHEN 'medium' THEN 2
                    WHEN 'low' THEN 3
                    ELSE 4
                END,
                a.detected_at DESC
        ) AS rn
    FROM alerts AS a
    WHERE a.status = 'open'
)
SELECT
    mt.company_id,
    mt.company_name,
    CASE
        WHEN oar.severity = 'high' THEN '위험'
        WHEN oar.severity IN ('medium', 'low') THEN '주의'
        ELSE '정상'
    END AS overall_status,
    CASE
        WHEN oar.severity = 'high' THEN 1
        WHEN oar.severity IN ('medium', 'low') THEN 2
        ELSE 3
    END AS status_rank,
    CASE
        WHEN oar.severity = 'high' THEN 1
        ELSE 0
    END AS is_risk,
    CASE
        WHEN oar.severity IN ('high', 'medium', 'low') THEN 1
        ELSE 0
    END AS is_watch,
    CASE
        WHEN oar.severity IS NULL THEN 1
        ELSE 0
    END AS is_normal,
    COALESCE(oar.open_alert_count, 0) AS open_alert_count,
    oar.alert_type AS latest_alert_type,
    oar.severity AS latest_severity,
    oar.detected_at AS latest_detected_at,
    CASE
        WHEN oar.alert_type = 'JOB_DROP' AND oar.severity = 'high'
            THEN '[위험] 채용 공고가 급감해 즉시 확인이 필요합니다.'
        WHEN oar.alert_type = 'JOB_DROP'
            THEN '[주의] 채용 공고가 급감해 추적이 필요합니다.'
        WHEN oar.alert_type = 'LEGAL_NEWS_SPIKE' AND oar.severity = 'high'
            THEN '[위험] 법적 리스크 뉴스가 급증해 즉시 확인이 필요합니다.'
        WHEN oar.alert_type = 'LEGAL_NEWS_SPIKE'
            THEN '[주의] 법적 리스크 뉴스가 늘어나 추적이 필요합니다.'
        ELSE '[정상] 현재 뚜렷한 이상 징후가 보이지 않습니다.'
    END AS headline,
    CASE
        WHEN oar.alert_type = 'JOB_DROP'
            THEN printf(
                '최근 7일 채용공고 %d건, 직전 3주 주간 평균 %.1f건 대비 하락했습니다.',
                COALESCE(js.job_recent_7d, 0),
                COALESCE(js.job_prior_21d / 3.0, 0.0)
            )
        WHEN oar.alert_type = 'LEGAL_NEWS_SPIKE'
            THEN printf(
                '최근 3일 법적 뉴스 점수 %d점, 직전 2주 3일 환산 평균 %.1f점 대비 상승했습니다.',
                COALESCE(ns.legal_recent_3d_score, 0),
                COALESCE(ns.legal_prior_14d_score / 14.0 * 3.0, 0.0)
            )
        ELSE printf(
            '최근 7일 채용공고 %d건, 최근 3일 법적 뉴스 점수 %d점 수준입니다.',
            COALESCE(js.job_recent_7d, 0),
            COALESCE(ns.legal_recent_3d_score, 0)
        )
    END AS detail_message,
    COALESCE(oar.reason, '현재는 open 상태 경보가 없습니다.') AS reason,
    COALESCE(js.job_recent_7d, 0) AS job_recent_7d,
    ROUND(COALESCE(js.job_prior_21d / 3.0, 0.0), 2) AS job_baseline_7d_avg,
    ROUND(
        COALESCE(
            js.job_recent_7d / NULLIF(js.job_prior_21d / 3.0, 0),
            0
        ),
        2
    ) AS job_change_ratio,
    COALESCE(ns.legal_recent_3d_score, 0) AS legal_recent_3d_score,
    ROUND(COALESCE(ns.legal_prior_14d_score / 14.0 * 3.0, 0.0), 2) AS legal_baseline_3d_avg,
    ROUND(
        COALESCE(
            ns.legal_recent_3d_score / NULLIF(ns.legal_prior_14d_score / 14.0 * 3.0, 0),
            0
        ),
        2
    ) AS legal_change_ratio
FROM monitor_targets AS mt
LEFT JOIN job_stats AS js
    ON js.company_id = mt.company_id
LEFT JOIN news_stats AS ns
    ON ns.company_id = mt.company_id
LEFT JOIN open_alerts_ranked AS oar
    ON oar.company_id = mt.company_id
   AND oar.rn = 1
WHERE mt.is_active = 1;
