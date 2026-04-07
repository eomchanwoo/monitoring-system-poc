# Early Warning SQLite + Superset PoC

SQLite, Python, Superset 조합으로 조기경보 시스템의 DB/UI 뼈대를 빠르게 검증하기 위한 최소 동작 예제다. 실제 외부 API, 크롤러, 알림 전송은 제외하고 더미 데이터와 시각화 구조에 집중한다.

## Structure

```text
monitoring-system-poc/
  data/
    early_warning.db
  docs/
    detection_criteria.md
    superset_guide.md
    technical_overview.md
  scripts/
    detect_alerts.py
    init_db.py
    seed_data.py
  sql/
    schema.sql
    views.sql
```

## Quick Start

1. 데이터베이스 생성

```powershell
python scripts/init_db.py --reset
```

2. 더미 데이터 적재

```powershell
python scripts/seed_data.py --reset --base-date 2026-04-07
```

3. 선택 사항: raw 데이터를 기준으로 샘플 alert 추가 생성

```powershell
python scripts/detect_alerts.py
```

4. Superset 실행 및 기본 자산 등록

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start_superset.ps1
```

실행 후 대시보드:

- `http://localhost:8088/superset/dashboard/early-warning-monitoring-poc/`

중지:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/stop_superset.ps1
```

## What Gets Created

- 테이블
  - `monitor_targets`
  - `raw_jobs`
  - `raw_news`
  - `alerts`
- 뷰
  - `job_daily_counts_v`
  - `news_daily_scores_v`
  - `alert_summary_v`
  - `job_detail_v`
  - `news_detail_v`
  - `company_status_summary_v`

시드 데이터는 아래 상태를 의도적으로 만든다.

- `컬리`, `오늘의집`: 채용 급감 패턴
- `당근`, `리멤버`: 법적 뉴스 급증 패턴
- `alerts`: `JOB_DROP`, `LEGAL_NEWS_SPIKE` 혼합 및 `open`/`closed` 상태 혼합

## Files

- [sql/schema.sql](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\sql\schema.sql): 기본 테이블 및 인덱스 정의
- [sql/views.sql](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\sql\views.sql): Superset 친화적 집계 뷰 정의
- [scripts/init_db.py](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\scripts\init_db.py): DB 초기화
- [scripts/seed_data.py](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\scripts\seed_data.py): 더미 데이터 적재
- [scripts/detect_alerts.py](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\scripts\detect_alerts.py): raw 데이터 기반 샘플 alert 생성
- [scripts/setup_superset_assets.py](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\scripts\setup_superset_assets.py): Superset database/dataset/dashboard 등록
- [scripts/build_superset_dashboard.py](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\scripts\build_superset_dashboard.py): 실제 차트와 대시보드 레이아웃 생성
- [scripts/start_superset.ps1](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\scripts\start_superset.ps1): Superset 실행 및 부트스트랩
- [docs/superset_guide.md](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\docs\superset_guide.md): Superset dataset/dashboard 구성 가이드
- [docs/detection_criteria.md](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\docs\detection_criteria.md): 상태 판단 기준, 기준선 계산, 임계값 설명
- [docs/technical_overview.md](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\docs\technical_overview.md): 신규 개발자용 기술 온보딩 문서

## Notes

- `seed_data.py`는 기본적으로 오늘 날짜를 기준으로 데이터를 생성한다.
- 반복 실행 시에는 `--reset` 옵션으로 기존 시드 데이터를 정리할 수 있다.
- Superset 로그인 기본 계정은 `admin` / `admin` 이다.
- `scripts/start_superset.ps1`는 SQLite 연결, dataset 등록, 대시보드 차트 생성까지 함께 처리한다.
- Superset 연결 및 대시보드 구성은 [docs/superset_guide.md](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\docs\superset_guide.md)를 따라가면 된다.
- 판단 기준과 상태 문구 생성 규칙은 [docs/detection_criteria.md](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\docs\detection_criteria.md)에 정리했다.
- 전체 기술 흐름과 코드 진입점은 [docs/technical_overview.md](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\docs\technical_overview.md)에 정리했다.
