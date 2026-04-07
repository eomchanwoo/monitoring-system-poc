from __future__ import annotations

import argparse
import http.cookiejar
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


SUPERSET_DATABASE_NAME = "early_warning_poc"
SUPERSET_SQLALCHEMY_URI = "sqlite:////app/data/early_warning.db?check_same_thread=false"
DATASETS = [
    "monitor_targets",
    "raw_jobs",
    "raw_news",
    "alerts",
    "job_daily_counts_v",
    "news_daily_scores_v",
    "alert_summary_v",
    "job_detail_v",
    "news_detail_v",
    "company_status_summary_v",
]
DATASET_CONFIGS: dict[str, dict[str, Any]] = {
    "raw_jobs": {
        "main_dttm_col": "posted_at",
        "temporal_columns": {
            "posted_at": {"type": "DATETIME", "is_dttm": True},
            "closed_at": {"type": "DATETIME", "is_dttm": True},
            "collected_at": {"type": "DATETIME", "is_dttm": True},
        },
        "column_labels": {
            "company_id": "기업 ID",
            "source": "채용 출처",
            "posting_id": "공고 ID",
            "title": "공고 제목",
            "posted_at": "게시 일시",
            "closed_at": "마감 일시",
            "url": "공고 URL",
            "collected_at": "수집 일시",
        },
    },
    "raw_news": {
        "main_dttm_col": "pub_date",
        "temporal_columns": {
            "pub_date": {"type": "DATETIME", "is_dttm": True},
            "collected_at": {"type": "DATETIME", "is_dttm": True},
        },
        "column_labels": {
            "company_id": "기업 ID",
            "source": "뉴스 출처",
            "title": "기사 제목",
            "description": "기사 설명",
            "link": "기사 URL",
            "pub_date": "발행 일시",
            "keyword_hits": "탐지 키워드",
            "legal_score": "법적 리스크 점수",
            "collected_at": "수집 일시",
        },
    },
    "alerts": {
        "main_dttm_col": "detected_at",
        "temporal_columns": {
            "detected_at": {"type": "DATETIME", "is_dttm": True},
        },
        "column_labels": {
            "company_id": "기업 ID",
            "alert_type": "경보 유형",
            "severity": "심각도",
            "reason": "판단 사유",
            "score": "점수",
            "detected_at": "탐지 일시",
            "status": "상태",
        },
    },
    "job_daily_counts_v": {
        "main_dttm_col": "event_date",
        "temporal_columns": {
            "event_date": {
                "type": "DATETIME",
                "is_dttm": True,
                "python_date_format": "%Y-%m-%d",
            },
        },
        "column_labels": {
            "company_id": "기업 ID",
            "company_name": "기업명",
            "event_date": "일자",
            "job_count": "채용공고 수",
        },
    },
    "news_daily_scores_v": {
        "main_dttm_col": "event_date",
        "temporal_columns": {
            "event_date": {
                "type": "DATETIME",
                "is_dttm": True,
                "python_date_format": "%Y-%m-%d",
            },
        },
        "column_labels": {
            "company_id": "기업 ID",
            "company_name": "기업명",
            "event_date": "일자",
            "news_count": "뉴스 건수",
            "legal_score_sum": "법적 뉴스 점수",
        },
    },
    "alert_summary_v": {
        "main_dttm_col": "detected_at",
        "temporal_columns": {
            "detected_at": {"type": "DATETIME", "is_dttm": True},
        },
        "column_labels": {
            "alert_id": "경보 ID",
            "company_id": "기업 ID",
            "company_name": "기업명",
            "alert_type": "경보 유형",
            "severity": "심각도",
            "reason": "판단 사유",
            "score": "점수",
            "detected_at": "탐지 일시",
            "status": "상태",
        },
    },
    "job_detail_v": {
        "main_dttm_col": "posted_at",
        "temporal_columns": {
            "posted_at": {"type": "DATETIME", "is_dttm": True},
            "closed_at": {"type": "DATETIME", "is_dttm": True},
            "collected_at": {"type": "DATETIME", "is_dttm": True},
        },
        "column_labels": {
            "id": "채용 원본 ID",
            "company_id": "기업 ID",
            "company_name": "기업명",
            "source": "채용 출처",
            "posting_id": "공고 ID",
            "title": "공고 제목",
            "posted_at": "게시 일시",
            "closed_at": "마감 일시",
            "url": "공고 URL",
            "collected_at": "수집 일시",
        },
    },
    "news_detail_v": {
        "main_dttm_col": "pub_date",
        "temporal_columns": {
            "pub_date": {"type": "DATETIME", "is_dttm": True},
            "collected_at": {"type": "DATETIME", "is_dttm": True},
        },
        "column_labels": {
            "id": "뉴스 원본 ID",
            "company_id": "기업 ID",
            "company_name": "기업명",
            "source": "뉴스 출처",
            "title": "기사 제목",
            "description": "기사 설명",
            "link": "기사 URL",
            "pub_date": "발행 일시",
            "keyword_hits": "탐지 키워드",
            "legal_score": "법적 리스크 점수",
            "collected_at": "수집 일시",
        },
    },
    "company_status_summary_v": {
        "main_dttm_col": "latest_detected_at",
        "temporal_columns": {
            "latest_detected_at": {"type": "DATETIME", "is_dttm": True},
        },
        "column_labels": {
            "company_id": "기업 ID",
            "company_name": "기업명",
            "overall_status": "현재 상태",
            "status_rank": "상태 정렬값",
            "is_risk": "위험 여부",
            "is_watch": "주의 이상 여부",
            "is_normal": "정상 여부",
            "open_alert_count": "오픈 경보 수",
            "latest_alert_type": "최근 경보 유형",
            "latest_severity": "최근 심각도",
            "latest_detected_at": "최근 탐지 일시",
            "headline": "상태 요약",
            "detail_message": "판단 근거 요약",
            "reason": "상세 사유",
            "job_recent_7d": "최근 7일 채용공고 수",
            "job_baseline_7d_avg": "채용 기준선(7일 평균)",
            "job_change_ratio": "채용 변화 비율",
            "legal_recent_3d_score": "최근 3일 법적 뉴스 점수",
            "legal_baseline_3d_avg": "뉴스 기준선(3일 환산)",
            "legal_change_ratio": "법적 뉴스 변화 비율",
        },
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Register local SQLite assets in Superset.")
    parser.add_argument("--base-url", default="http://localhost:8088", help="Superset base URL")
    parser.add_argument("--username", default="admin", help="Superset username")
    parser.add_argument("--password", default="admin", help="Superset password")
    parser.add_argument(
        "--timeout-seconds",
        type=int,
        default=180,
        help="How long to wait for the Superset server to become ready.",
    )
    return parser.parse_args()


class SupersetClient:
    def __init__(self, base_url: str, username: str, password: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.access_token = ""
        self.csrf_token = ""
        self.cookie_jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookie_jar))

    def _request(
        self,
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        body = None
        request_headers = {"Accept": "application/json"}
        if headers:
            request_headers.update(headers)
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            request_headers["Content-Type"] = "application/json"

        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=body,
            headers=request_headers,
            method=method,
        )

        try:
            with self.opener.open(request) as response:
                content_type = response.headers.get("Content-Type", "")
                raw = response.read()
                if "application/json" in content_type and raw:
                    return json.loads(raw.decode("utf-8"))
                return raw.decode("utf-8")
        except urllib.error.HTTPError as exc:
            details = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"{method} {path} failed: HTTP {exc.code} - {details}") from exc

    def wait_until_ready(self, timeout_seconds: int) -> None:
        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            try:
                self._request("GET", "/health")
                return
            except Exception:
                time.sleep(3)
        raise TimeoutError(f"Superset was not ready within {timeout_seconds} seconds.")

    def authenticate(self) -> None:
        response = self._request(
            "POST",
            "/api/v1/security/login",
            payload={
                "username": self.username,
                "password": self.password,
                "provider": "db",
                "refresh": True,
            },
        )
        self.access_token = response["access_token"]
        csrf = self._request(
            "GET",
            "/api/v1/security/csrf_token/",
            headers={"Authorization": f"Bearer {self.access_token}"},
        )
        self.csrf_token = csrf["result"]

    def _auth_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "X-CSRFToken": self.csrf_token,
            "Referer": self.base_url,
        }

    def list_databases(self) -> list[dict[str, Any]]:
        response = self._request(
            "GET",
            "/api/v1/database/?page_size=100",
            headers=self._auth_headers(),
        )
        return response.get("result", [])

    def create_database(self) -> int:
        for database in self.list_databases():
            if database.get("database_name") == SUPERSET_DATABASE_NAME or database.get("name") == SUPERSET_DATABASE_NAME:
                return int(database["id"])

        response = self._request(
            "POST",
            "/api/v1/database/",
            headers=self._auth_headers(),
            payload={
                "database_name": SUPERSET_DATABASE_NAME,
                "sqlalchemy_uri": SUPERSET_SQLALCHEMY_URI,
                "expose_in_sqllab": True,
                "allow_run_async": False,
                "allow_ctas": False,
                "allow_cvas": False,
                "allow_dml": False,
                "allow_file_upload": False,
                "extra": json.dumps({"metadata_params": {}, "engine_params": {}}),
            },
        )
        return int(response["id"])

    def list_datasets(self) -> list[dict[str, Any]]:
        response = self._request(
            "GET",
            "/api/v1/dataset/?page_size=200",
            headers=self._auth_headers(),
        )
        return response.get("result", [])

    def get_dataset_by_name(self, table_name: str) -> dict[str, Any]:
        for dataset in self.list_datasets():
            if dataset.get("table_name") == table_name:
                return dataset
        raise KeyError(f"Dataset not found: {table_name}")

    def get_dataset(self, dataset_id: int) -> dict[str, Any]:
        response = self._request(
            "GET",
            f"/api/v1/dataset/{dataset_id}",
            headers=self._auth_headers(),
        )
        return response["result"]

    def create_dataset(self, database_id: int, table_name: str) -> int:
        for dataset in self.list_datasets():
            if dataset.get("table_name") == table_name and int(dataset.get("database", {}).get("id", -1)) == database_id:
                return int(dataset["id"])

        response = self._request(
            "POST",
            "/api/v1/dataset/",
            headers=self._auth_headers(),
            payload={
                "database": database_id,
                "schema": None,
                "table_name": table_name,
            },
        )
        return int(response["id"])

    def refresh_dataset(self, dataset_id: int) -> None:
        self._request(
            "PUT",
            f"/api/v1/dataset/{dataset_id}/refresh",
            headers=self._auth_headers(),
            payload={"extra_metadata": True},
        )

    def update_dataset(self, dataset_id: int, payload: dict[str, Any]) -> None:
        self._request(
            "PUT",
            f"/api/v1/dataset/{dataset_id}",
            headers=self._auth_headers(),
            payload=payload,
        )

    def ensure_dashboard(self) -> int:
        for dashboard in self.list_dashboards():
            if dashboard.get("dashboard_title") == "Early Warning Monitoring PoC":
                return int(dashboard["id"])

        created = self._request(
            "POST",
            "/api/v1/dashboard/",
            headers=self._auth_headers(),
            payload={
                "dashboard_title": "Early Warning Monitoring PoC",
                "slug": "early-warning-monitoring-poc",
                "published": True,
            },
        )
        return int(created["id"])

    def list_dashboards(self) -> list[dict[str, Any]]:
        response = self._request(
            "GET",
            "/api/v1/dashboard/?page_size=100",
            headers=self._auth_headers(),
        )
        return response.get("result", [])

    def update_dashboard(self, dashboard_id: int, payload: dict[str, Any]) -> None:
        self._request(
            "PUT",
            f"/api/v1/dashboard/{dashboard_id}",
            headers=self._auth_headers(),
            payload=payload,
        )

    def list_charts(self) -> list[dict[str, Any]]:
        response = self._request(
            "GET",
            "/api/v1/chart/?page_size=200",
            headers=self._auth_headers(),
        )
        return response.get("result", [])

    def upsert_chart(self, payload: dict[str, Any]) -> dict[str, Any]:
        for chart in self.list_charts():
            if chart.get("slice_name") == payload["slice_name"]:
                return self._request(
                    "PUT",
                    f"/api/v1/chart/{chart['id']}",
                    headers=self._auth_headers(),
                    payload=payload,
                )

        return self._request(
            "POST",
            "/api/v1/chart/",
            headers=self._auth_headers(),
            payload=payload,
        )


def main() -> None:
    args = parse_args()
    client = SupersetClient(args.base_url, args.username, args.password)
    client.wait_until_ready(args.timeout_seconds)
    client.authenticate()

    database_id = client.create_database()
    print(f"Database ready: id={database_id}")

    for dataset in DATASETS:
        dataset_id = client.create_dataset(database_id, dataset)
        print(f"Dataset ready: {dataset} (id={dataset_id})")
        client.refresh_dataset(dataset_id)
        dataset_config = DATASET_CONFIGS.get(dataset)
        if not dataset_config:
            continue

        current_dataset = client.get_dataset(dataset_id)
        temporal_columns = dataset_config.get("temporal_columns", {})
        column_labels = dataset_config.get("column_labels", {})
        updated_columns = []
        for column in current_dataset.get("columns", []):
            column_payload = {
                "id": column.get("id"),
                "column_name": column["column_name"],
                "type": column.get("type"),
                "advanced_data_type": column.get("advanced_data_type"),
                "verbose_name": column_labels.get(
                    column["column_name"],
                    column.get("verbose_name"),
                ),
                "description": column.get("description"),
                "expression": column.get("expression"),
                "extra": column.get("extra"),
                "filterable": column.get("filterable", True),
                "groupby": column.get("groupby", True),
                "is_active": column.get("is_active", True),
                "is_dttm": column.get("is_dttm", False),
                "python_date_format": column.get("python_date_format"),
                "uuid": column.get("uuid"),
            }
            overrides = temporal_columns.get(column["column_name"])
            if overrides:
                column_payload.update(overrides)
            updated_columns.append(column_payload)

        client.update_dataset(
            dataset_id,
            {
                "table_name": current_dataset["table_name"],
                "database_id": current_dataset["database"]["id"],
                "schema": current_dataset.get("schema"),
                "main_dttm_col": dataset_config["main_dttm_col"],
                "columns": updated_columns,
            },
        )
        print(
            f"Dataset configured: {dataset} (main_dttm_col={dataset_config['main_dttm_col']})"
        )

    dashboard_id = client.ensure_dashboard()
    print(f"Dashboard ready: id={dashboard_id}")


if __name__ == "__main__":
    main()
