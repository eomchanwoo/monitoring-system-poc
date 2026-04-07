# 조기경보 시스템 PoC 요구사항 문서

## 1. 목적
이 문서는 내부 검토용 조기경보 시스템 PoC를 빠르게 구축하기 위한 요구사항을 정리한 문서다. 구현 대상은 **DB + UI 뼈대**이며, 실제 외부 API 연동, 크롤링 안정화, 알림 훅 연동은 이번 범위에서 제외한다.

목표는 다음과 같다.

- SQLite + Python + Superset 조합으로 최소 동작 가능한 PoC를 구축한다.
- 데이터가 누적 저장되는 구조를 먼저 만든다.
- 조기경보 시스템이 어떤 흐름으로 동작하는지 UI에서 납득 가능하게 보여준다.
- 이후 API 또는 크롤링 수집기를 붙여도 구조를 크게 바꾸지 않도록 설계한다.

---

## 2. 이번 PoC의 범위

### 포함
- SQLite DB 스키마 설계 및 생성
- Python으로 초기화/더미 데이터 적재 스크립트 작성
- Superset에서 사용할 수 있는 테이블/뷰 설계
- Superset 대시보드 구성을 위한 데이터 구조 정리
- 더미 데이터를 넣고 UI에서 다음을 확인 가능하도록 구성
  - 모니터링 기업 목록
  - 최근 경보 목록
  - 채용 데이터 추이
  - 뉴스 데이터 추이
  - 기업별 상세 데이터 조회

### 제외
- 실제 채용공고 API 연동
- 실제 뉴스 API 연동
- 실제 크롤러 구현
- Slack/Email/Webhook 등 알림 훅 연동
- 회사명 정규화 및 alias 체계 고도화
- LLM 요약 기능
- 운영 배포/보안/권한 체계 고도화

즉, 이번 단계는 **“시스템이 이런 식으로 굴러가겠다”를 보여주는 구조물**을 만드는 것이 목적이다.

---

## 3. 기술 스택

- DB: **SQLite**
- 언어: **Python 3.x**
- UI: **Apache Superset**
- 데이터 입력: **Python 스크립트를 통한 더미 데이터 insert**

원칙:
- Superset은 **시각화/UI 전용**으로 사용한다.
- 수집/판정/가공 로직은 Python 또는 SQL에서 처리한다.
- 원본 데이터와 경보 결과는 분리 저장한다.

---

## 4. 핵심 설계 원칙

1. **현재 상태 업데이트가 아니라 이력 누적 저장 구조로 간다.**  
   조기경보는 급증/급감 같은 시계열 비교가 핵심이므로, 과거 데이터가 반드시 남아 있어야 한다.

2. **원본(raw) 데이터와 alert 결과를 분리한다.**  
   나중에 룰을 바꿔도 원본을 기준으로 재계산할 수 있어야 한다.

3. **이번 단계에서는 실제 알림 전송이 아니라 alert row 생성까지를 완료로 본다.**

4. **UI는 화려함보다 구조 이해를 우선한다.**  
   Superset에서 테이블, KPI, 시계열 차트 중심으로 구성한다.

5. **나중에 collector만 교체 가능해야 한다.**  
   지금은 더미 데이터지만, 이후 API/크롤링 데이터가 같은 테이블 구조로 들어오도록 설계한다.

---

## 5. 전체 시스템 플로우

이번 PoC에서 가정하는 최종 플로우는 아래와 같다.

1. 모니터링 대상 기업 목록이 존재한다.
2. 외부 수집기(API 또는 크롤링)가 주기적으로 데이터를 가져온다.
3. 가져온 데이터는 raw 테이블에 누적 저장된다.
4. 별도 판정 로직이 raw 데이터를 기준으로 지표를 계산한다.
5. 조건을 만족하면 alerts 테이블에 경보가 생성된다.
6. Superset은 raw / aggregate / alerts를 시각화한다.

이번 단계에서는 2~5 중 실제 수집은 더미 데이터로 대체한다.

---

## 6. DB 요구사항

최소 테이블은 아래 4개로 시작한다.

### 6.1 monitor_targets
모니터링 대상 기업 목록

필수 컬럼:
- `company_id` INTEGER PRIMARY KEY AUTOINCREMENT
- `company_name` TEXT NOT NULL
- `news_query` TEXT
- `job_query` TEXT
- `is_active` INTEGER DEFAULT 1
- `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP

설명:
- 초기에는 회사명 정규화를 깊게 하지 않는다.
- `news_query`, `job_query`는 우선 company_name과 동일하게 넣어도 된다.

### 6.2 raw_jobs
채용 데이터 원본

필수 컬럼:
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `company_id` INTEGER NOT NULL
- `source` TEXT NOT NULL
- `posting_id` TEXT
- `title` TEXT
- `posted_at` DATETIME
- `closed_at` DATETIME
- `url` TEXT
- `collected_at` DATETIME DEFAULT CURRENT_TIMESTAMP

설명:
- 실제 API/크롤링이 붙었을 때도 그대로 사용할 테이블
- `collected_at`은 반드시 유지
- posting_id가 없으면 이후 hash 기반 식별자 사용 가능

### 6.3 raw_news
뉴스 데이터 원본

필수 컬럼:
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `company_id` INTEGER NOT NULL
- `source` TEXT NOT NULL
- `title` TEXT
- `description` TEXT
- `link` TEXT
- `pub_date` DATETIME
- `keyword_hits` TEXT
- `legal_score` INTEGER DEFAULT 0
- `collected_at` DATETIME DEFAULT CURRENT_TIMESTAMP

설명:
- `keyword_hits`는 우선 콤마 구분 문자열로 저장해도 무방
- `legal_score`는 추후 룰 계산용 필드

### 6.4 alerts
경보 결과

필수 컬럼:
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `company_id` INTEGER NOT NULL
- `alert_type` TEXT NOT NULL
- `severity` TEXT NOT NULL
- `reason` TEXT
- `score` REAL
- `detected_at` DATETIME DEFAULT CURRENT_TIMESTAMP
- `status` TEXT DEFAULT 'open'

설명:
- 이번 PoC에서는 실제 알림 전송 대신 alerts row 생성 자체를 결과물로 본다.
- alert_type 예시
  - `JOB_DROP`
  - `LEGAL_NEWS_SPIKE`

---

## 7. 추가 뷰(view) 요구사항

Superset에서 사용하기 쉽도록 아래 view를 생성하는 것을 권장한다.

### 7.1 job_daily_counts_v
기업별 날짜별 채용공고 건수

필드 예시:
- company_id
- company_name
- event_date
- job_count

### 7.2 news_daily_scores_v
기업별 날짜별 뉴스 score 집계

필드 예시:
- company_id
- company_name
- event_date
- news_count
- legal_score_sum

### 7.3 alert_summary_v
최근 경보 요약

필드 예시:
- alert_id
- company_name
- alert_type
- severity
- reason
- score
- detected_at
- status

가능하면 Superset에서는 원본 raw 테이블보다 위 view 위주로 시각화한다.

---

## 8. 더미 데이터 요구사항

실제 외부 연동 전에도 UI가 살아 있어야 하므로 아래 수준의 더미 데이터를 생성한다.

### monitor_targets
최소 5개 기업
예시:
- 컬리
- 당근
- 직방
- 오늘의집
- 리멤버

### raw_jobs
- 기업별 최소 10~20건 이상
- 날짜 분포가 최근 8주 이상 되도록 생성
- 일부 기업은 최근 7일 공고 수가 급감한 것처럼 보이게 생성

### raw_news
- 기업별 최소 10~20건 이상
- 날짜 분포가 최근 30일 이상 되도록 생성
- 일부 기업은 최근 3일 legal_score가 급증한 것처럼 보이게 생성

### alerts
- 최소 4~6건 정도 미리 생성
- JOB_DROP, LEGAL_NEWS_SPIKE 두 종류가 모두 포함되도록 구성

목적:
- Superset에서 “이상징후가 눈에 보이게” 만드는 것이 핵심

---

## 9. UI 요구사항 (Superset)

대시보드는 1개 메인 대시보드 기준으로 설계한다.

### 9.1 상단 KPI 카드
표시 항목:
- 모니터링 기업 수
- 전체 오픈 경보 수
- 채용 급감 경보 수
- 법적 뉴스 급증 경보 수

### 9.2 최근 경보 테이블
표시 컬럼:
- 기업명
- 경보 유형
- 심각도
- 사유
- 점수
- 발생 시각
- 상태

필터:
- 기업명
- alert_type
- severity
- status
- detected_at 기간

### 9.3 채용 추이 차트
- 기업별 날짜별 채용공고 수 line chart 또는 bar chart
- 기업 필터 가능해야 함

### 9.4 뉴스 추이 차트
- 기업별 날짜별 legal_score 합계 line chart
- 기업 필터 가능해야 함

### 9.5 원본 데이터 상세 테이블
별도 탭 또는 하단 섹션 형태로 아래 두 개를 보여준다.
- 최근 채용 원본 데이터
- 최근 뉴스 원본 데이터

목적:
- 경보가 왜 떴는지 사용자가 추적할 수 있어야 한다.

---

## 10. Python 스크립트 요구사항

최소 아래 스크립트가 필요하다.

### 10.1 init_db.py
역할:
- SQLite DB 생성
- 테이블 생성
- view 생성

### 10.2 seed_data.py
역할:
- monitor_targets insert
- raw_jobs 더미 데이터 insert
- raw_news 더미 데이터 insert
- alerts 더미 데이터 insert

### 10.3 optional: detect_alerts.py
역할:
- raw 데이터를 기준으로 alerts를 생성하는 예시 로직
- 실제 고도화 목적은 아니고 구조 설명용 샘플이면 충분

주의:
- 이번 단계에서는 detect_alerts.py가 반드시 정교할 필요는 없다.
- 간단한 룰 샘플 구현만 있어도 충분하다.

---

## 11. 폴더 구조 예시

```text
project/
  data/
    early_warning.db
  sql/
    schema.sql
    views.sql
  scripts/
    init_db.py
    seed_data.py
    detect_alerts.py
  docs/
    requirements.md
```

필수는 아니지만 구조를 이 정도로 정리하면 이후 확장이 편하다.

---

## 12. Superset 연결 요구사항

- SQLite 파일을 Superset에서 datasource로 연결 가능해야 한다.
- raw 테이블 및 view를 dataset으로 등록한다.
- 메인 대시보드 1개를 생성한다.
- 필터와 차트가 정상 동작해야 한다.

구현 시 주의:
- Superset는 UI/시각화 용도이며, 수집/판정 로직은 Python/SQL에서 처리한다.
- 이번 단계에서는 Superset 자체의 alert/report 기능은 사용하지 않는다.

---

## 13. 완료 기준 (Acceptance Criteria)

아래를 만족하면 이번 PoC 1차 완료로 본다.

1. SQLite DB 파일이 생성된다.
2. 4개 기본 테이블이 생성된다.
3. 더미 데이터가 정상 적재된다.
4. Superset에서 SQLite datasource 연결이 된다.
5. 아래 항목이 대시보드에서 확인 가능하다.
   - 모니터링 기업 수
   - 최근 경보 목록
   - 기업별 채용 추이
   - 기업별 뉴스 점수 추이
   - 원본 데이터 테이블
6. 적어도 1개 이상의 채용 급감 사례와 1개 이상의 법적 뉴스 급증 사례가 UI에서 시각적으로 구분된다.

---

## 14. 구현 우선순위

### 1순위
- DB 스키마 생성
- 더미 데이터 적재
- Superset 연결
- 기본 대시보드 생성

### 2순위
- view 정리
- 필터 추가
- 차트 개선

### 3순위
- detect_alerts.py 샘플 구현
- 지표 계산 로직 보강

현재는 **1순위 완료가 가장 중요**하다.

---

## 15. 비목표(Non-goals)

이번 단계에서 하지 않아도 되는 것:
- 사람인/워크넷/네이버 뉴스 실제 연동
- 완벽한 기업명 정규화
- 실시간 처리
- 웹서비스형 사용자 관리
- 알림 전송 자동화
- 운영 환경 배포 자동화
- 모델/AI 정교화

---

## 16. 에이전트에게 기대하는 산출물

에이전트는 아래를 최종 산출물로 제공해야 한다.

1. `schema.sql` 또는 이에 준하는 DB 생성 코드
2. `init_db.py`
3. `seed_data.py`
4. Superset에서 사용할 dataset/view 정의 가이드
5. 메인 대시보드 구성안
6. 실행 방법 README 또는 간단한 사용 방법 문서

가장 중요한 것은 **바로 실행해 볼 수 있는 최소 동작 버전**이다.

---

## 17. 요청사항 요약

한 줄로 요약하면 아래와 같다.

> SQLite + Python + Superset 기반으로, 조기경보 시스템의 DB/UI 뼈대를 우선 구축해 달라. 실제 외부 API/크롤링/알림 연동은 제외하고, 더미 데이터를 기반으로 채용 급감 및 법적 뉴스 급증 같은 이상징후가 대시보드에서 보이도록 만들어 달라.

이 문서를 기준으로 구현을 진행하면 된다.