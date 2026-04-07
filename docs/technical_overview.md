# 기술 온보딩 문서

이 문서는 이 프로젝트를 처음 보는 개발자가 빠르게 구조를 파악하고 개발에 참여할 수 있도록, 현재 코드 기준의 기술 흐름을 정리한 문서다. 기획 배경보다는 아래 항목에 집중한다.

- 어떤 컴포넌트가 있는지
- SQLite 스키마와 뷰가 어떤 역할을 하는지
- 시드 데이터가 어떤 형태로 생성되는지
- alert가 어떻게 계산되는지
- Superset에 어떤 방식으로 적재되고 대시보드가 어떻게 구성되는지

## 1. 프로젝트 한 줄 요약

이 프로젝트는 `SQLite + Python + Apache Superset` 조합으로 조기경보 대시보드의 데이터 모델, 샘플 탐지 로직, 시각화 구성을 검증하는 PoC다.

핵심 흐름은 아래와 같다.

1. SQLite DB 생성
2. 더미 원천 데이터 적재
3. raw 데이터 기반 alert 계산
4. Superset 컨테이너 기동
5. Superset metadata DB에 SQLite datasource/dataset/chart/dashboard 자동 등록
6. 사용자는 Superset 대시보드에서 기업 상태, 근거 지표, 추이, 원본 데이터를 확인

## 2. 저장소 구조

주요 파일만 보면 아래 정도로 이해하면 된다.

```text
monitoring-system-poc/
  data/
    early_warning.db
  docs/
    detection_criteria.md
    review_followups.md
    superset_guide.md
    technical_overview.md
  scripts/
    init_db.py
    seed_data.py
    detect_alerts.py
    setup_superset_assets.py
    build_superset_dashboard.py
    start_superset.ps1
    stop_superset.ps1
  sql/
    schema.sql
    views.sql
  superset/
    Dockerfile
    entrypoint.sh
    superset_config.py
  docker-compose.yml
```

개발자가 처음 읽기 좋은 순서는 아래다.

1. `sql/schema.sql`
2. `sql/views.sql`
3. `scripts/seed_data.py`
4. `scripts/detect_alerts.py`
5. `scripts/setup_superset_assets.py`
6. `scripts/build_superset_dashboard.py`
7. `scripts/start_superset.ps1`

## 3. 실행 흐름

### 3.1 DB 초기화

`scripts/init_db.py`는 아래 두 SQL 파일을 순서대로 실행한다.

- `sql/schema.sql`
- `sql/views.sql`

실행 예시:

```powershell
python scripts/init_db.py --reset
```

동작은 단순하다.

- `--reset`이 있으면 기존 `data/early_warning.db` 파일 삭제
- SQLite 연결 생성
- 테이블/인덱스 생성
- 뷰 생성

즉, 이 스크립트는 프로젝트의 물리 스키마와 논리 뷰를 한 번에 세팅하는 진입점이다.

### 3.2 시드 데이터 적재

`scripts/seed_data.py`는 PoC 시연용 더미 데이터를 생성한다.

실행 예시:

```powershell
python scripts/seed_data.py --reset --base-date 2026-04-07
```

핵심 특징은 아래와 같다.

- 난수 시드가 `20260407`로 고정되어 있어 재현 가능
- `--base-date` 기준으로 시계열을 생성
- `monitor_targets`, `raw_jobs`, `raw_news`, `alerts`를 함께 채움
- `--reset` 시 기존 row를 삭제하고 다시 적재

### 3.3 alert 계산

`scripts/detect_alerts.py`는 raw 데이터 기반으로 추가 alert를 계산한다.

실행 예시:

```powershell
python scripts/detect_alerts.py
```

현재는 두 가지 유형만 계산한다.

- `JOB_DROP`
- `LEGAL_NEWS_SPIKE`

이 스크립트는 실행 시작 시 기존 `open` alert 중 같은 `company_id + alert_type` 조합의 중복 건을 먼저 정리하고, 이후 탐지 결과를 기존 open alert에 update 또는 신규 insert 한다.

즉, 현재 모델은 "회사별 alert 유형당 살아 있는 incident 1건"에 가깝다.

### 3.4 Superset 기동 및 자산 등록

`scripts/start_superset.ps1`는 아래 순서로 동작한다.

1. `docker compose up -d --build`
2. `python scripts/setup_superset_assets.py`
3. `python scripts/build_superset_dashboard.py`

즉, 단순히 컨테이너만 띄우는 것이 아니라 Superset 내부 metadata도 자동으로 구성한다.

## 4. 데이터 저장 구조

이 프로젝트에는 데이터 저장소가 사실상 두 개 있다.

### 4.1 비즈니스 데이터 저장소: SQLite

파일:

- `data/early_warning.db`

저장 내용:

- 모니터링 기업
- 원천 채용 데이터
- 원천 뉴스 데이터
- alert 데이터
- Superset에서 읽기 쉬운 집계용 뷰

### 4.2 Superset metadata 저장소: PostgreSQL

컨테이너:

- `early-warning-superset-db`

저장 내용:

- Superset 사용자
- datasource 정의
- dataset metadata
- chart metadata
- dashboard metadata

중요한 점은 Superset이 실제 비즈니스 데이터를 Postgres에 저장하는 것이 아니라, SQLite를 읽는 방법과 대시보드 구성을 Postgres metadata DB에 저장한다는 것이다.

## 5. SQLite 스키마

정의 파일:

- `sql/schema.sql`

### 5.1 `monitor_targets`

모니터링 대상 기업 마스터다.

주요 컬럼:

- `company_id`: PK
- `company_name`: 기업명
- `news_query`: 뉴스 검색용 쿼리 문자열
- `job_query`: 채용 검색용 쿼리 문자열
- `is_active`: 활성 여부
- `created_at`: 생성 시각

현재 PoC에서는 실제 수집기를 붙이지 않았기 때문에 `news_query`, `job_query`는 사실상 placeholder 성격이 강하다.

### 5.2 `raw_jobs`

채용 공고 원본 테이블이다.

주요 컬럼:

- `id`: PK
- `company_id`: `monitor_targets` FK
- `source`: 출처
- `posting_id`: 외부 공고 ID
- `title`: 공고 제목
- `posted_at`: 게시 시각
- `closed_at`: 마감 시각
- `url`: 원본 URL
- `collected_at`: 수집 시각

### 5.3 `raw_news`

뉴스 원본 테이블이다.

주요 컬럼:

- `id`: PK
- `company_id`: `monitor_targets` FK
- `source`: 출처
- `title`: 기사 제목
- `description`: 설명
- `link`: 기사 URL
- `pub_date`: 발행 시각
- `keyword_hits`: 탐지 키워드 문자열
- `legal_score`: 법적 리스크 점수
- `collected_at`: 수집 시각

### 5.4 `alerts`

탐지 결과 또는 수동 삽입 경보를 저장한다.

주요 컬럼:

- `id`: PK
- `company_id`: `monitor_targets` FK
- `alert_type`: 경보 유형
- `severity`: `high | medium | low`
- `reason`: 설명
- `score`: 정량 점수
- `detected_at`: 탐지 시각
- `status`: `open | closed`

현재는 아래 partial unique index가 있다.

- `uq_alerts_open_company_type`

의미는 "같은 회사와 같은 경보 유형에 대해 open alert는 1건만 유지"다.

## 6. SQLite 뷰 구조

정의 파일:

- `sql/views.sql`

### 6.1 `job_daily_counts_v`

`raw_jobs`를 일 단위로 집계한 뷰다.

컬럼:

- `company_id`
- `company_name`
- `event_date`
- `job_count`

Superset line chart의 채용 추이 datasource로 사용한다.

### 6.2 `news_daily_scores_v`

`raw_news`를 일 단위로 집계한 뷰다.

컬럼:

- `company_id`
- `company_name`
- `event_date`
- `news_count`
- `legal_score_sum`

Superset line chart의 뉴스 추이 datasource로 사용한다.

### 6.3 `alert_summary_v`

`alerts`와 `monitor_targets`를 join한 기본 요약 뷰다.

컬럼:

- `alert_id`
- `company_id`
- `company_name`
- `alert_type`
- `severity`
- `reason`
- `score`
- `detected_at`
- `status`

### 6.4 `job_detail_v`

채용 원본 상세 테이블용 뷰다.

컬럼:

- `id`
- `company_id`
- `company_name`
- `source`
- `posting_id`
- `title`
- `posted_at`
- `closed_at`
- `url`
- `collected_at`

### 6.5 `news_detail_v`

뉴스 원본 상세 테이블용 뷰다.

컬럼:

- `id`
- `company_id`
- `company_name`
- `source`
- `title`
- `description`
- `link`
- `pub_date`
- `keyword_hits`
- `legal_score`
- `collected_at`

### 6.6 `company_status_summary_v`

이 프로젝트에서 가장 중요한 뷰다. 사용자에게 보여 줄 상태 요약을 거의 이 뷰 하나에서 만든다.

이 뷰는 아래 역할을 함께 수행한다.

- 최근 채용/뉴스 수치 계산
- 기준선 계산
- 변화 비율 계산
- 대표 open alert 선택
- `정상/주의/위험` 상태 매핑
- 화면용 `headline`, `detail_message`, `reason` 생성

주요 컬럼:

- `overall_status`
- `status_rank`
- `is_risk`
- `is_watch`
- `is_normal`
- `open_alert_count`
- `latest_alert_type`
- `latest_severity`
- `latest_detected_at`
- `headline`
- `detail_message`
- `reason`
- `job_recent_7d`
- `job_baseline_7d_avg`
- `job_change_ratio`
- `legal_recent_3d_score`
- `legal_baseline_3d_avg`
- `legal_change_ratio`

대시보드 상단 KPI, 상태 요약 표, 근거 지표 표는 모두 사실상 이 뷰 하나를 기반으로 한다.

## 7. 시드 데이터 구조

구현 파일:

- `scripts/seed_data.py`

### 7.1 대상 기업

현재 시드 대상은 5개다.

- `컬리`
- `당근`
- `직방`
- `오늘의집`
- `리멤버`

각 회사는 아래 파라미터를 갖는다.

- `source_job`
- `source_news`
- `job_baseline`
- `job_recent`
- `news_baseline`
- `news_recent`
- `legal_baseline`
- `legal_recent`

이 파라미터는 "평소에는 어느 정도 데이터가 나오고, 최근 며칠은 어떤 패턴을 보이게 할 것인가"를 제어한다.

### 7.2 채용 데이터 생성 방식

채용 데이터는 `base_date - 55일`부터 `base_date`까지 총 56일 구간에 대해 생성한다.

규칙은 대략 아래와 같다.

- 최근 7일은 `job_recent` 값을 기반으로 생성
- 그 이전은 `job_baseline` 값을 기반으로 생성
- 평일/주말 패턴을 다르게 둠
- 약간의 난수와 seasonal offset을 섞음
- 제목은 고정된 `JOB_TITLES` 목록을 순환 사용

결과적으로 특정 회사는 최근 7일 채용량이 확실히 줄어든 형태를 만들 수 있다.

### 7.3 뉴스 데이터 생성 방식

뉴스 데이터는 `base_date - 29일`부터 `base_date`까지 총 30일 구간에 대해 생성한다.

규칙은 대략 아래와 같다.

- 최근 3일은 `news_recent`, `legal_recent`를 기반으로 생성
- 그 이전은 `news_baseline`, `legal_baseline`를 기반으로 생성
- 기사 건수와 `legal_score`를 함께 제어
- 제목/설명은 dummy 텍스트로 생성

결과적으로 특정 회사는 최근 3일 `legal_score` 합계가 급격히 올라간 형태를 만들 수 있다.

### 7.4 수동 alert 시드

시드 스크립트는 raw 데이터 외에도 일부 alert를 직접 넣는다.

현재는 6건이 들어간다.

- `컬리`: `JOB_DROP` open/closed 혼합
- `오늘의집`: `JOB_DROP`
- `당근`: `LEGAL_NEWS_SPIKE` open/closed 혼합
- `리멤버`: `LEGAL_NEWS_SPIKE`

즉, 시드 직후에도 이미 대시보드에 상태가 보이도록 일부 alert를 직접 심어 둔 상태다.

## 8. alert 계산 로직

구현 파일:

- `scripts/detect_alerts.py`

세부 기준은 [detection_criteria.md](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\docs\detection_criteria.md)에 따로 정리되어 있고, 여기서는 코드 흐름 중심으로 본다.

### 8.1 기준 시점

탐지 기준일은 시스템 현재 시간이 아니라 raw 데이터 안의 최신 날짜다.

- 채용은 `MAX(posted_at or collected_at)`
- 뉴스는 `MAX(pub_date or collected_at)`

### 8.2 실행 순서

`detect_alerts.py`는 아래 순서로 동작한다.

1. DB 존재 여부 확인
2. 기존 `open` alert 중 중복 건 정리
3. raw 데이터의 최신 날짜로 `detected_day` 계산
4. `JOB_DROP` SQL 실행
5. `LEGAL_NEWS_SPIKE` SQL 실행
6. 각 결과를 기존 open alert에 update 또는 신규 insert

### 8.3 `JOB_DROP`

개념적으로는 아래 비교다.

- 최근 7일 채용 수
- 직전 21일의 주간 환산 평균

결과 score를 기반으로 `high/medium/low`를 나누고, open alert를 upsert 한다.

### 8.4 `LEGAL_NEWS_SPIKE`

개념적으로는 아래 비교다.

- 최근 3일 법적 뉴스 점수 합계
- 직전 14일의 3일 환산 평균

이 역시 score 기반으로 심각도를 나누고 open alert를 upsert 한다.

### 8.5 중복 open alert 처리

현재 구현의 중요한 점은 아래다.

- 같은 `company_id + alert_type` 조합의 open alert는 1건만 유지
- 기존 중복 open alert는 실행 시 자동 `closed`
- 탐지 결과가 다시 나오면 기존 open alert row를 update

따라서 대시보드의 `open_alert_count`는 "현재 살아 있는 이슈 수"에 가깝게 유지된다.

## 9. Superset 컨테이너 구성

구현 파일:

- `docker-compose.yml`
- `superset/Dockerfile`
- `superset/entrypoint.sh`
- `superset/superset_config.py`

### 9.1 컨테이너

`docker-compose.yml`에는 서비스가 두 개 있다.

- `superset-db`: Superset metadata용 PostgreSQL
- `superset`: Apache Superset 앱

### 9.2 SQLite 마운트

호스트의 `./data` 디렉터리가 컨테이너 내부 `/app/data`로 마운트된다.

그래서 Superset은 아래 URI로 SQLite 파일을 읽는다.

```text
sqlite:////app/data/early_warning.db?check_same_thread=false
```

### 9.3 Superset 앱 시작 방식

`superset/entrypoint.sh`는 아래 순서로 실행된다.

1. `superset db upgrade`
2. admin 계정 생성 시도
3. `superset init`
4. gunicorn으로 앱 기동

즉, 컨테이너 재기동만으로도 Superset 기본 메타데이터는 자동 초기화된다.

## 10. Superset datasource/dataset 등록 흐름

구현 파일:

- `scripts/setup_superset_assets.py`

이 스크립트는 Superset REST API를 직접 호출하는 방식으로 구성되어 있다.

### 10.1 `SupersetClient`

내부적으로 아래 작업을 담당한다.

- 로그인
- CSRF token 획득
- database list/create
- dataset list/create/refresh/update
- dashboard list/create/update
- chart list/upsert

즉, Superset에 대한 최소한의 bootstrap client 역할을 한다.

### 10.2 등록되는 database

자동 등록 database:

- display name: `early_warning_poc`
- URI: `sqlite:////app/data/early_warning.db?check_same_thread=false`

### 10.3 등록되는 dataset

자동 등록 대상:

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

### 10.4 dataset metadata 보정

Superset은 SQLite view의 날짜 컬럼을 자동으로 제대로 인식하지 못할 수 있어서, 스크립트는 dataset 생성 후 추가 보정을 수행한다.

예:

- `job_daily_counts_v.main_dttm_col = event_date`
- `news_daily_scores_v.main_dttm_col = event_date`
- `job_detail_v.main_dttm_col = posted_at`
- `news_detail_v.main_dttm_col = pub_date`
- `company_status_summary_v.main_dttm_col = latest_detected_at`

또 temporal column의 `type`, `is_dttm`, `python_date_format`까지 같이 보정한다.

이 단계가 없으면 line chart에서 datetime column 오류가 발생할 수 있다.

## 11. Superset 대시보드 생성 흐름

구현 파일:

- `scripts/build_superset_dashboard.py`

이 스크립트는 chart payload와 dashboard layout JSON을 직접 만들어 Superset API에 등록한다.

### 11.1 생성되는 chart

현재 생성되는 chart는 10개다.

- `모니터링 기업 수`
- `주의 이상 기업 수`
- `위험 기업 수`
- `오픈 경보 수`
- `기업 상태 요약`
- `판단 근거 지표`
- `기업별 채용 추이`
- `기업별 법적 뉴스 추이`
- `최근 채용 원본 데이터`
- `최근 뉴스 원본 데이터`

### 11.2 dashboard layout

레이아웃은 코드에서 row 단위로 고정 생성한다.

- KPI row
- 상태 요약 row
- 근거 지표 row
- 추이 차트 row
- 원본 데이터 row

즉, UI에서 수동 배치한 것이 아니라 `position_json`을 코드로 구성해서 dashboard metadata에 저장한다.

### 11.3 native filter

기본 native filter는 하나다.

- 이름: `기업 선택`
- 대상 컬럼: `company_name`

이 필터는 KPI, 상태 요약, 근거 지표, 추이 차트, 상세 테이블 전반에 적용된다.

## 12. 사용자가 실제로 보게 되는 화면

사용자는 대시보드에서 아래 순서로 정보를 보게 된다.

### 12.1 상단 KPI

기반 dataset:

- `company_status_summary_v`

보여주는 것:

- 전체 기업 수
- 주의 이상 기업 수
- 위험 기업 수
- 오픈 경보 수

### 12.2 상태 요약 테이블

기반 dataset:

- `company_status_summary_v`

보여주는 것:

- 기업명
- 상태(`정상/주의/위험`)
- `headline`
- `detail_message`
- 최근 경보 유형/심각도/시각

즉, 사용자는 여기서 “이 회사가 왜 위험인지”를 문장 단위로 먼저 읽게 된다.

### 12.3 근거 지표 테이블

기반 dataset:

- `company_status_summary_v`

보여주는 것:

- 최근 채용 수
- 채용 기준선
- 채용 변화 비율
- 최근 법적 뉴스 점수
- 뉴스 기준선
- 뉴스 변화 비율
- reason

### 12.4 추이 차트

기반 dataset:

- `job_daily_counts_v`
- `news_daily_scores_v`

보여주는 것:

- 기업별 일자별 채용 추이
- 기업별 일자별 법적 뉴스 점수 추이

### 12.5 원본 상세 테이블

기반 dataset:

- `job_detail_v`
- `news_detail_v`

보여주는 것:

- 실제 채용 row
- 실제 뉴스 row

즉, 구조적으로는 `집계 상태 -> 정량 근거 -> 시계열 -> 원본 row` 순서다.

## 13. 개발 시 자주 건드리는 포인트

### 13.1 테이블/뷰를 바꿨을 때

다시 반영하려면 보통 아래 순서가 필요하다.

```powershell
python scripts/init_db.py --reset
python scripts/seed_data.py --reset --base-date 2026-04-07
python scripts/detect_alerts.py
python scripts/setup_superset_assets.py
python scripts/build_superset_dashboard.py
```

Superset까지 한 번에 다시 띄우고 싶으면 아래로 충분하다.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start_superset.ps1
```

### 13.2 시드 패턴을 바꾸고 싶을 때

수정 위치:

- `scripts/seed_data.py`의 `COMPANIES`
- `generate_jobs`
- `generate_news`
- `build_alert_rows`

즉, "어떤 회사가 어떤 패턴을 보이게 할지"는 대부분 이 파일에서 조절한다.

### 13.3 상태 계산을 바꾸고 싶을 때

수정 위치:

- `scripts/detect_alerts.py`
- `sql/views.sql`

전자는 alert 발생 자체를 바꾸고, 후자는 대시보드에 노출되는 기준선/문구/집계 컬럼을 바꾼다.

### 13.4 대시보드 구성을 바꾸고 싶을 때

수정 위치:

- `scripts/build_superset_dashboard.py`

여기서 아래를 바꾼다.

- chart 종류
- metric
- columns
- dashboard layout
- native filter

## 14. 빠른 체크리스트

새 개발자가 로컬에서 빠르게 확인하려면 아래만 보면 된다.

1. `python scripts/init_db.py --reset`
2. `python scripts/seed_data.py --reset --base-date 2026-04-07`
3. `python scripts/detect_alerts.py`
4. `powershell -ExecutionPolicy Bypass -File scripts/start_superset.ps1`
5. `http://localhost:8088/superset/dashboard/early-warning-monitoring-poc/` 접속

정상이라면 아래가 보여야 한다.

- 상태 요약 테이블
- 채용/뉴스 추이 line chart
- 특정 기업 선택 시 차트/테이블 필터링
- `컬리`, `오늘의집`의 채용 급감
- `당근`, `리멤버`의 법적 뉴스 급증

## 15. 관련 문서

- [README.md](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\README.md): 빠른 실행 방법
- [docs/superset_guide.md](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\docs\superset_guide.md): Superset 구성 설명
- [docs/detection_criteria.md](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\docs\detection_criteria.md): 판단 기준 상세
- [docs/review_followups.md](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\docs\review_followups.md): 리뷰 후속 과제
