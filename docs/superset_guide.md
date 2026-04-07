# Superset Guide

## 1. Start Superset

워크스페이스 루트에서 아래 명령으로 Superset를 실행한다.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start_superset.ps1
```

접속 정보:

- URL: `http://localhost:8088`
- Username: `admin`
- Password: `admin`
- Dashboard URL: `http://localhost:8088/superset/dashboard/early-warning-monitoring-poc/`

## 2. Connect SQLite

`scripts/start_superset.ps1`는 아래 database를 자동으로 등록한다.

- Database display name: `early_warning_poc`
- SQLAlchemy URI: `sqlite:////app/data/early_warning.db?check_same_thread=false`

SQLite 파일은 컨테이너 내부에서 `/app/data/early_warning.db`로 마운트된다.

## 3. Register Datasets

아래 dataset은 자동 등록된다.

- `monitor_targets`
- `raw_jobs`
- `raw_news`
- `alerts`
- `job_daily_counts_v`
- `news_daily_scores_v`
- `alert_summary_v`
- `job_detail_v`
- `news_detail_v`
- `company_status_summary_v`

권장 기본 설정:

- `job_daily_counts_v.event_date`: temporal column
- `news_daily_scores_v.event_date`: temporal column
- `alert_summary_v.detected_at`: temporal column
- `alerts.status`, `alerts.alert_type`, `alerts.severity`: filterable dimensions
- `monitor_targets.company_name`: filter source

## 4. Main Dashboard Layout

대시보드 이름: `Early Warning Monitoring PoC`

자동화 스크립트는 아래 구성을 실제로 생성한다.

상단 KPI 카드 4개:

- 모니터링 기업 수
  - Dataset: `company_status_summary_v`
  - Metric: `COUNT(company_id)`
- 주의 이상 기업 수
  - Dataset: `company_status_summary_v`
  - Metric: `SUM(is_watch)`
- 위험 기업 수
  - Dataset: `company_status_summary_v`
  - Metric: `SUM(is_risk)`
- 전체 오픈 경보 수
  - Dataset: `company_status_summary_v`
  - Metric: `SUM(open_alert_count)`

중단 테이블:

- 기업 상태 요약
  - Dataset: `company_status_summary_v`
  - Columns: `company_name`, `overall_status`, `headline`, `detail_message`, `open_alert_count`, `latest_alert_type`, `latest_severity`, `latest_detected_at`
- 판단 근거 지표
  - Dataset: `company_status_summary_v`
  - Columns: `company_name`, `job_recent_7d`, `job_baseline_7d_avg`, `job_change_ratio`, `legal_recent_3d_score`, `legal_baseline_3d_avg`, `legal_change_ratio`, `reason`

하단 차트:

- 채용 추이 line chart
  - Dataset: `job_daily_counts_v`
  - Time column: `event_date`
  - Metric: `SUM(job_count)`
  - Series: `company_name`
- 뉴스 추이 line chart
  - Dataset: `news_daily_scores_v`
  - Time column: `event_date`
  - Metric: `SUM(legal_score_sum)`
  - Series: `company_name`

하단 상세 테이블 2개:

- 최근 채용 원본 데이터
  - Dataset: `job_detail_v`
  - Sort: `posted_at DESC`
- 최근 뉴스 원본 데이터
  - Dataset: `news_detail_v`
  - Sort: `pub_date DESC`

## 5. Native Filter Recommendations

자동화 스크립트는 `기업 선택` native filter를 함께 생성한다.

- Target column: `company_name`
- Scope: KPI, 상태 요약, 근거 지표, 추이 차트, 상세 테이블 전반

필요하면 이후 아래 필터를 추가해 확장할 수 있다.

- 상태 구분: `overall_status`
- 경보 유형: `latest_alert_type`
- 발생 시각: `latest_detected_at`

## 6. Visual Checkpoints

시드 데이터 기준으로 아래가 눈에 띄어야 한다.

- `컬리`, `오늘의집`: 최근 7일 채용공고 수 하락
- `당근`, `리멤버`: 최근 3일 legal score 급증
- 상태 요약 테이블에 `[위험]`, `[주의]`, `[정상]` 문구가 함께 보여 한눈에 상태를 파악할 수 있음
- `기업 선택` 필터로 특정 회사를 고르면 아래 추이와 상세 데이터가 함께 좁혀져 근거 확인이 쉬움
