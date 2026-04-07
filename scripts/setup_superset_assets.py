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

    dashboard_id = client.ensure_dashboard()
    print(f"Dashboard ready: id={dashboard_id}")


if __name__ == "__main__":
    main()
