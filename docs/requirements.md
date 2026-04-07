# PoC Requirements Snapshot

원본 요구사항 문서:

- [sqlite_python_superset_poc_requirements.md](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\docs\sqlite_python_superset_poc_requirements.md)

현재 구현은 아래 목표를 기준으로 맞췄다.

- SQLite + Python + Superset 기반 최소 동작 PoC
- raw 데이터와 alert 결과를 분리한 누적 저장 구조
- 더미 데이터를 통한 채용 급감 / 법적 뉴스 급증 시나리오 표현
- Superset에서 바로 dataset 등록 가능한 테이블/뷰 제공
- 실행용 스크립트와 대시보드 구성 가이드 포함

이번 범위에서 제외한 항목:

- 실제 채용 API / 뉴스 API / 크롤러 연동
- 알림 전송 훅
- LLM 요약
- 운영 배포 및 권한 체계

산출물 매핑:

- DB 스키마: [schema.sql](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\sql\schema.sql)
- 뷰 정의: [views.sql](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\sql\views.sql)
- DB 초기화: [init_db.py](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\scripts\init_db.py)
- 더미 적재: [seed_data.py](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\scripts\seed_data.py)
- 샘플 탐지: [detect_alerts.py](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\scripts\detect_alerts.py)
- Superset 가이드: [superset_guide.md](C:\Users\엄찬우\ddock-ddock\monitoring-system-poc\docs\superset_guide.md)
