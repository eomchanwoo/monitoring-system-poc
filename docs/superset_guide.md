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

권장 기본 설정:

- `job_daily_counts_v.event_date`: temporal column
- `news_daily_scores_v.event_date`: temporal column
- `alert_summary_v.detected_at`: temporal column
- `alerts.status`, `alerts.alert_type`, `alerts.severity`: filterable dimensions
- `monitor_targets.company_name`: filter source

## 4. Main Dashboard Layout

대시보드 이름 예시: `Early Warning Monitoring PoC`

자동화 스크립트는 빈 대시보드까지 생성한다. 아래 구성을 기준으로 차트를 추가하면 요구사항 대시보드가 완성된다.

상단 KPI 카드 4개:

- 모니터링 기업 수
  - Dataset: `monitor_targets`
  - Metric: `COUNT(*)`
  - Filter: `is_active = 1`
- 전체 오픈 경보 수
  - Dataset: `alerts`
  - Metric: `COUNT(*)`
  - Filter: `status = 'open'`
- 채용 급감 경보 수
  - Dataset: `alerts`
  - Metric: `COUNT(*)`
  - Filter: `status = 'open' AND alert_type = 'JOB_DROP'`
- 법적 뉴스 급증 경보 수
  - Dataset: `alerts`
  - Metric: `COUNT(*)`
  - Filter: `status = 'open' AND alert_type = 'LEGAL_NEWS_SPIKE'`

중단 테이블:

- 최근 경보 테이블
  - Dataset: `alert_summary_v`
  - Columns: `company_name`, `alert_type`, `severity`, `reason`, `score`, `detected_at`, `status`
  - Sort: `detected_at DESC`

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
  - Dataset: `raw_jobs`
  - Sort: `collected_at DESC`
- 최근 뉴스 원본 데이터
  - Dataset: `raw_news`
  - Sort: `collected_at DESC`

## 5. Native Filter Recommendations

메인 대시보드에 아래 필터를 추가하면 요구사항과 가장 잘 맞는다.

- 기업명: `company_name`
- 경보 유형: `alert_type`
- 심각도: `severity`
- 상태: `status`
- 발생 기간: `detected_at`

차트 필터 스코프 권장:

- 기업명 필터는 모든 차트와 원본 테이블에 적용
- 경보 관련 필터는 경보 KPI/테이블에 적용
- 날짜 필터는 경보 테이블과 시계열 차트에 적용

## 6. Visual Checkpoints

시드 데이터 기준으로 아래가 눈에 띄어야 한다.

- `컬리`, `오늘의집`: 최근 7일 채용공고 수 하락
- `당근`, `리멤버`: 최근 3일 legal score 급증
- `alert_summary_v`: open/closed 상태가 섞여 있어 필터 동작 확인 가능
