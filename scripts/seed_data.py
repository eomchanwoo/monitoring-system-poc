from __future__ import annotations

import argparse
import random
import sqlite3
from datetime import date, datetime, time, timedelta
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "early_warning.db"
RANDOM_SEED = 20260407

COMPANIES = [
    {
        "name": "컬리",
        "source_job": "WANTED",
        "source_news": "NAVER_NEWS",
        "job_baseline": 2.6,
        "job_recent": 0.4,
        "news_baseline": 0.8,
        "news_recent": 1.0,
        "legal_baseline": (0, 1),
        "legal_recent": (1, 3),
    },
    {
        "name": "당근",
        "source_job": "GREENHOUSE",
        "source_news": "GOOGLE_NEWS",
        "job_baseline": 2.0,
        "job_recent": 1.8,
        "news_baseline": 0.9,
        "news_recent": 2.4,
        "legal_baseline": (0, 2),
        "legal_recent": (4, 8),
    },
    {
        "name": "직방",
        "source_job": "ROCKETPUNCH",
        "source_news": "NAVER_NEWS",
        "job_baseline": 1.4,
        "job_recent": 1.2,
        "news_baseline": 0.7,
        "news_recent": 0.6,
        "legal_baseline": (0, 1),
        "legal_recent": (0, 1),
    },
    {
        "name": "오늘의집",
        "source_job": "JUMPIT",
        "source_news": "GOOGLE_NEWS",
        "job_baseline": 2.3,
        "job_recent": 0.3,
        "news_baseline": 0.8,
        "news_recent": 0.9,
        "legal_baseline": (0, 1),
        "legal_recent": (1, 2),
    },
    {
        "name": "리멤버",
        "source_job": "WANTED",
        "source_news": "NAVER_NEWS",
        "job_baseline": 1.8,
        "job_recent": 1.6,
        "news_baseline": 0.9,
        "news_recent": 2.2,
        "legal_baseline": (0, 2),
        "legal_recent": (5, 9),
    },
]

JOB_TITLES = [
    "Backend Engineer",
    "Frontend Engineer",
    "Data Analyst",
    "Product Manager",
    "Machine Learning Engineer",
    "Sales Operations Manager",
    "Business Development Manager",
    "DevOps Engineer",
    "QA Engineer",
    "Security Engineer",
]

NEWS_TOPICS = [
    "규제 이슈",
    "수사 관련 보도",
    "투자 유치",
    "서비스 출시",
    "인력 확충",
    "사업 재편",
    "파트너십 체결",
    "법무 검토",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed dummy data into the early warning SQLite database.")
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DB_PATH,
        help=f"SQLite database file path (default: {DB_PATH})",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing rows before inserting fresh seed data.",
    )
    parser.add_argument(
        "--base-date",
        type=str,
        default=date.today().isoformat(),
        help="Anchor date in YYYY-MM-DD format for deterministic timelines.",
    )
    return parser.parse_args()


def daterange(start: date, end: date):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def combine(day: date, hour: int) -> str:
    return datetime.combine(day, time(hour=hour, minute=0)).isoformat(sep=" ")


def generate_jobs(company_id: int, company: dict[str, object], base_date: date, rng: random.Random):
    rows = []
    start_date = base_date - timedelta(days=55)
    role_offset = company_id * 17
    running_id = 1

    for offset, day in enumerate(daterange(start_date, base_date)):
        recent_window = (base_date - day).days <= 6
        weekday = day.weekday()
        if weekday >= 5:
            target = 0 if recent_window else 1
        else:
            baseline = company["job_recent"] if recent_window else company["job_baseline"]
            seasonal = ((offset + role_offset) % 4) * 0.15
            target = max(0, int(round(float(baseline) + seasonal + rng.uniform(-0.35, 0.35))))

        for count in range(target):
            posted_at = combine(day, 9 + (count % 7))
            closed_at = combine(day + timedelta(days=20 + ((offset + count) % 10)), 18)
            title = JOB_TITLES[(offset + count + role_offset) % len(JOB_TITLES)]
            posting_id = f"{company['name']}-JOB-{day:%Y%m%d}-{running_id:03d}"
            rows.append(
                (
                    company_id,
                    company["source_job"],
                    posting_id,
                    f"{company['name']} {title}",
                    posted_at,
                    closed_at,
                    f"https://example.com/jobs/{posting_id}",
                    combine(day, 23),
                )
            )
            running_id += 1

    return rows


def generate_news(company_id: int, company: dict[str, object], base_date: date, rng: random.Random):
    rows = []
    start_date = base_date - timedelta(days=29)
    running_id = 1

    for offset, day in enumerate(daterange(start_date, base_date)):
        recent_window = (base_date - day).days <= 2
        baseline = company["news_recent"] if recent_window else company["news_baseline"]
        article_count = max(0, int(round(float(baseline) + rng.uniform(-0.25, 0.45))))

        for count in range(article_count):
            low, high = company["legal_recent"] if recent_window else company["legal_baseline"]
            legal_score = rng.randint(int(low), int(high))
            topic = NEWS_TOPICS[(offset + count + company_id) % len(NEWS_TOPICS)]
            keyword_hits = ["채용", "구조조정"] if "JOB" in topic else ["규제", "소송", "당국"]
            article_id = f"{company['name']}-NEWS-{day:%Y%m%d}-{running_id:03d}"
            rows.append(
                (
                    company_id,
                    company["source_news"],
                    f"{company['name']} {topic} 동향 {running_id}",
                    f"{company['name']} 관련 {topic} 이슈를 추적하기 위한 더미 기사입니다.",
                    f"https://example.com/news/{article_id}",
                    combine(day, 8 + (count % 8)),
                    ",".join(keyword_hits),
                    legal_score,
                    combine(day, 22),
                )
            )
            running_id += 1

    return rows


def build_alert_rows(company_lookup: dict[str, int], base_date: date):
    detected_at = lambda days_ago, hour: combine(base_date - timedelta(days=days_ago), hour)
    return [
        (
            company_lookup["컬리"],
            "JOB_DROP",
            "high",
            "최근 7일 채용공고 수가 직전 3주 평균 대비 70% 이상 감소했습니다.",
            0.29,
            detected_at(1, 9),
            "open",
        ),
        (
            company_lookup["오늘의집"],
            "JOB_DROP",
            "medium",
            "최근 7일 채용공고 수가 직전 3주 평균 대비 절반 이하로 내려갔습니다.",
            0.43,
            detected_at(2, 10),
            "open",
        ),
        (
            company_lookup["당근"],
            "LEGAL_NEWS_SPIKE",
            "high",
            "최근 3일 법적 리스크 뉴스 점수가 직전 2주 평균 대비 급증했습니다.",
            2.85,
            detected_at(0, 8),
            "open",
        ),
        (
            company_lookup["리멤버"],
            "LEGAL_NEWS_SPIKE",
            "medium",
            "최근 3일 법적 리스크 뉴스 점수가 평시 대비 2배 이상 높습니다.",
            2.21,
            detected_at(1, 11),
            "open",
        ),
        (
            company_lookup["당근"],
            "LEGAL_NEWS_SPIKE",
            "low",
            "단기 법무 뉴스 증가가 감지되었으나 현재는 안정화 추세입니다.",
            1.37,
            detected_at(5, 15),
            "closed",
        ),
        (
            company_lookup["컬리"],
            "JOB_DROP",
            "medium",
            "주간 채용량 하락이 지속적으로 관찰되어 추적 대상에 포함했습니다.",
            0.52,
            detected_at(6, 14),
            "closed",
        ),
    ]


def validate_database_exists(db_path: Path) -> None:
    if not db_path.exists():
        raise FileNotFoundError(
            f"Database file not found at {db_path}. Run scripts/init_db.py first."
        )


def main() -> None:
    args = parse_args()
    db_path = args.db_path.resolve()
    base_date = datetime.strptime(args.base_date, "%Y-%m-%d").date()
    validate_database_exists(db_path)

    rng = random.Random(RANDOM_SEED)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        cur = conn.cursor()

        if args.reset:
            cur.executescript(
                """
                DELETE FROM alerts;
                DELETE FROM raw_news;
                DELETE FROM raw_jobs;
                DELETE FROM monitor_targets;
                DELETE FROM sqlite_sequence
                WHERE name IN ('monitor_targets', 'raw_jobs', 'raw_news', 'alerts');
                """
            )

        cur.executemany(
            """
            INSERT INTO monitor_targets (company_name, news_query, job_query)
            VALUES (?, ?, ?)
            """,
            [(company["name"], company["name"], company["name"]) for company in COMPANIES],
        )

        company_lookup = {
            row[1]: row[0]
            for row in cur.execute(
                "SELECT company_id, company_name FROM monitor_targets ORDER BY company_id"
            )
        }

        job_rows = []
        news_rows = []
        for company in COMPANIES:
            company_id = company_lookup[company["name"]]
            job_rows.extend(generate_jobs(company_id, company, base_date, rng))
            news_rows.extend(generate_news(company_id, company, base_date, rng))

        cur.executemany(
            """
            INSERT INTO raw_jobs (
                company_id, source, posting_id, title, posted_at, closed_at, url, collected_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            job_rows,
        )

        cur.executemany(
            """
            INSERT INTO raw_news (
                company_id, source, title, description, link, pub_date, keyword_hits,
                legal_score, collected_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            news_rows,
        )

        cur.executemany(
            """
            INSERT INTO alerts (
                company_id, alert_type, severity, reason, score, detected_at, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            build_alert_rows(company_lookup, base_date),
        )

        conn.commit()
    finally:
        conn.close()

    print(f"Seeded monitor_targets: {len(COMPANIES)}")
    print(f"Seeded raw_jobs: {len(job_rows)}")
    print(f"Seeded raw_news: {len(news_rows)}")
    print("Seeded alerts: 6")
    print(f"Seed base date: {base_date.isoformat()}")


if __name__ == "__main__":
    main()
