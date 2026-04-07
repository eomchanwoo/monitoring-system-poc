from __future__ import annotations

import argparse
import json
import re
from typing import Any

from setup_superset_assets import SupersetClient


DASHBOARD_TITLE = "Early Warning Monitoring PoC"
DASHBOARD_SLUG = "early-warning-monitoring-poc"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the Early Warning Superset dashboard.")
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


def slugify(value: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_").lower()
    return normalized or "value"


def sql_metric(expression: str, label: str) -> dict[str, Any]:
    return {
        "expressionType": "SQL",
        "sqlExpression": expression,
        "label": label,
        "optionName": f"metric_{slugify(label)}",
    }


def table_chart_payload(
    *,
    slice_name: str,
    datasource_id: int,
    columns: list[str],
    dashboards: list[int],
    order_by_cols: list[str] | None = None,
    row_limit: int = 1000,
) -> dict[str, Any]:
    params = {
        "datasource": f"{datasource_id}__table",
        "viz_type": "table",
        "query_mode": "raw",
        "groupby": [],
        "all_columns": columns,
        "percent_metrics": [],
        "adhoc_filters": [],
        "order_by_cols": order_by_cols or [],
        "row_limit": row_limit,
        "server_page_length": 10,
        "order_desc": True,
        "table_timestamp_format": "smart_date",
        "show_cell_bars": False,
        "color_pn": False,
        "allow_render_html": True,
        "include_search": True,
        "extra_form_data": {},
        "dashboards": dashboards,
    }
    return {
        "slice_name": slice_name,
        "viz_type": "table",
        "datasource_id": datasource_id,
        "datasource_type": "table",
        "params": json.dumps(params, ensure_ascii=False),
        "dashboards": dashboards,
    }


def big_number_total_payload(
    *,
    slice_name: str,
    datasource_id: int,
    metric: dict[str, Any],
    dashboards: list[int],
) -> dict[str, Any]:
    params = {
        "datasource": f"{datasource_id}__table",
        "viz_type": "big_number_total",
        "metric": metric,
        "adhoc_filters": [],
        "show_trend_line": False,
        "start_y_axis_at_zero": True,
        "header_font_size": 0.4,
        "subheader_font_size": 0.16,
        "y_axis_format": "SMART_NUMBER",
        "time_format": "smart_date",
        "extra_form_data": {},
        "dashboards": dashboards,
    }
    return {
        "slice_name": slice_name,
        "viz_type": "big_number_total",
        "datasource_id": datasource_id,
        "datasource_type": "table",
        "params": json.dumps(params, ensure_ascii=False),
        "dashboards": dashboards,
    }


def timeseries_line_payload(
    *,
    slice_name: str,
    datasource_id: int,
    granularity: str,
    groupby: list[str],
    metric: dict[str, Any],
    dashboards: list[int],
    y_axis_label: str,
) -> dict[str, Any]:
    params = {
        "adhoc_filters": [],
        "annotation_layers": [],
        "color_scheme": "supersetColors",
        "comparison_type": "values",
        "datasource": f"{datasource_id}__table",
        "granularity_sqla": granularity,
        "groupby": groupby,
        "line_interpolation": "linear",
        "metrics": [metric],
        "order_desc": True,
        "queryFields": {"groupby": "groupby", "metrics": "metrics"},
        "rich_tooltip": True,
        "row_limit": 10000,
        "show_brush": "auto",
        "show_controls": False,
        "show_legend": True,
        "time_compare": [],
        "time_grain_sqla": "P1D",
        "time_range": "No filter",
        "url_params": {},
        "viz_type": "echarts_timeseries_line",
        "x_axis_format": "smart_date",
        "x_axis_label": "",
        "x_ticks_layout": "auto",
        "y_axis_bounds": [None, None],
        "y_axis_format": "SMART_NUMBER",
        "y_axis_label": y_axis_label,
        "extra_form_data": {},
        "dashboards": dashboards,
    }
    return {
        "slice_name": slice_name,
        "viz_type": "echarts_timeseries_line",
        "datasource_id": datasource_id,
        "datasource_type": "table",
        "params": json.dumps(params, ensure_ascii=False),
        "dashboards": dashboards,
    }


def build_layout(charts: dict[str, dict[str, Any]]) -> dict[str, Any]:
    layout = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"id": "ROOT_ID", "type": "ROOT", "children": ["GRID_ID"]},
        "GRID_ID": {
            "id": "GRID_ID",
            "type": "GRID",
            "parents": ["ROOT_ID"],
            "children": [
                "ROW-KPI",
                "ROW-STATUS",
                "ROW-EVIDENCE",
                "ROW-TRENDS",
                "ROW-DETAILS",
            ],
        },
        "HEADER_ID": {"id": "HEADER_ID", "type": "HEADER", "meta": {"text": DASHBOARD_TITLE}},
        "ROW-KPI": {
            "id": "ROW-KPI",
            "type": "ROW",
            "parents": ["ROOT_ID", "GRID_ID"],
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
            "children": [
                "CHART-monitor_count",
                "CHART-watch_count",
                "CHART-risk_count",
                "CHART-open_alert_count",
            ],
        },
        "ROW-STATUS": {
            "id": "ROW-STATUS",
            "type": "ROW",
            "parents": ["ROOT_ID", "GRID_ID"],
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
            "children": ["CHART-status_summary"],
        },
        "ROW-EVIDENCE": {
            "id": "ROW-EVIDENCE",
            "type": "ROW",
            "parents": ["ROOT_ID", "GRID_ID"],
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
            "children": ["CHART-status_evidence"],
        },
        "ROW-TRENDS": {
            "id": "ROW-TRENDS",
            "type": "ROW",
            "parents": ["ROOT_ID", "GRID_ID"],
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
            "children": ["CHART-job_trend", "CHART-news_trend"],
        },
        "ROW-DETAILS": {
            "id": "ROW-DETAILS",
            "type": "ROW",
            "parents": ["ROOT_ID", "GRID_ID"],
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
            "children": ["CHART-job_detail", "CHART-news_detail"],
        },
    }

    chart_meta = {
        "monitor_count": (3, 16),
        "watch_count": (3, 16),
        "risk_count": (3, 16),
        "open_alert_count": (3, 16),
        "status_summary": (12, 32),
        "status_evidence": (12, 26),
        "job_trend": (6, 38),
        "news_trend": (6, 38),
        "job_detail": (6, 34),
        "news_detail": (6, 34),
    }

    parents_map = {
        "monitor_count": ["ROOT_ID", "GRID_ID", "ROW-KPI"],
        "watch_count": ["ROOT_ID", "GRID_ID", "ROW-KPI"],
        "risk_count": ["ROOT_ID", "GRID_ID", "ROW-KPI"],
        "open_alert_count": ["ROOT_ID", "GRID_ID", "ROW-KPI"],
        "status_summary": ["ROOT_ID", "GRID_ID", "ROW-STATUS"],
        "status_evidence": ["ROOT_ID", "GRID_ID", "ROW-EVIDENCE"],
        "job_trend": ["ROOT_ID", "GRID_ID", "ROW-TRENDS"],
        "news_trend": ["ROOT_ID", "GRID_ID", "ROW-TRENDS"],
        "job_detail": ["ROOT_ID", "GRID_ID", "ROW-DETAILS"],
        "news_detail": ["ROOT_ID", "GRID_ID", "ROW-DETAILS"],
    }

    for key, chart in charts.items():
        width, height = chart_meta[key]
        layout[f"CHART-{key}"] = {
            "id": f"CHART-{key}",
            "type": "CHART",
            "children": [],
            "parents": parents_map[key],
            "meta": {
                "chartId": chart["id"],
                "uuid": chart["uuid"],
                "sliceName": chart["slice_name"],
                "width": width,
                "height": height,
            },
        }

    return layout


def build_native_filters(charts: dict[str, dict[str, Any]], company_status_dataset: dict[str, Any]) -> list[dict[str, Any]]:
    all_chart_ids = [chart["id"] for chart in charts.values()]
    return [
        {
            "id": "NATIVE_FILTER-company_name",
            "controlValues": {
                "enableEmptyFilter": False,
                "defaultToFirstItem": False,
                "multiSelect": False,
                "searchAllOptions": False,
                "inverseSelection": False,
            },
            "name": "기업 선택",
            "filterType": "filter_select",
            "targets": [
                {
                    "column": {"name": "company_name"},
                    "datasetUuid": company_status_dataset["uuid"],
                }
            ],
            "defaultDataMask": {"extraFormData": {}, "filterState": {}, "ownState": {}},
            "cascadeParentIds": [],
            "scope": {"rootPath": ["ROOT_ID"], "excluded": []},
            "type": "NATIVE_FILTER",
            "description": "",
            "chartsInScope": all_chart_ids,
            "tabsInScope": [],
        }
    ]


def main() -> None:
    args = parse_args()
    client = SupersetClient(args.base_url, args.username, args.password)
    client.wait_until_ready(args.timeout_seconds)
    client.authenticate()

    dashboard_id = client.ensure_dashboard()
    datasets = {dataset["table_name"]: dataset for dataset in client.list_datasets()}

    company_status_dataset = datasets["company_status_summary_v"]
    job_daily_dataset = datasets["job_daily_counts_v"]
    news_daily_dataset = datasets["news_daily_scores_v"]
    job_detail_dataset = datasets["job_detail_v"]
    news_detail_dataset = datasets["news_detail_v"]
    alert_summary_dataset = datasets["alert_summary_v"]

    chart_payloads = {
        "monitor_count": big_number_total_payload(
            slice_name="모니터링 기업 수",
            datasource_id=company_status_dataset["id"],
            metric=sql_metric("COUNT(company_id)", "모니터링 기업 수"),
            dashboards=[dashboard_id],
        ),
        "watch_count": big_number_total_payload(
            slice_name="주의 이상 기업 수",
            datasource_id=company_status_dataset["id"],
            metric=sql_metric("SUM(is_watch)", "주의 이상 기업 수"),
            dashboards=[dashboard_id],
        ),
        "risk_count": big_number_total_payload(
            slice_name="위험 기업 수",
            datasource_id=company_status_dataset["id"],
            metric=sql_metric("SUM(is_risk)", "위험 기업 수"),
            dashboards=[dashboard_id],
        ),
        "open_alert_count": big_number_total_payload(
            slice_name="오픈 경보 수",
            datasource_id=company_status_dataset["id"],
            metric=sql_metric("SUM(open_alert_count)", "오픈 경보 수"),
            dashboards=[dashboard_id],
        ),
        "status_summary": table_chart_payload(
            slice_name="기업 상태 요약",
            datasource_id=company_status_dataset["id"],
            columns=[
                "company_name",
                "overall_status",
                "headline",
                "detail_message",
                "open_alert_count",
                "latest_alert_type",
                "latest_severity",
                "latest_detected_at",
            ],
            dashboards=[dashboard_id],
            order_by_cols=['["status_rank", false]', '["open_alert_count", true]'],
            row_limit=50,
        ),
        "status_evidence": table_chart_payload(
            slice_name="판단 근거 지표",
            datasource_id=company_status_dataset["id"],
            columns=[
                "company_name",
                "job_recent_7d",
                "job_baseline_7d_avg",
                "job_change_ratio",
                "legal_recent_3d_score",
                "legal_baseline_3d_avg",
                "legal_change_ratio",
                "reason",
            ],
            dashboards=[dashboard_id],
            order_by_cols=['["status_rank", false]'],
            row_limit=50,
        ),
        "job_trend": timeseries_line_payload(
            slice_name="기업별 채용 추이",
            datasource_id=job_daily_dataset["id"],
            granularity="event_date",
            groupby=["company_name"],
            metric=sql_metric("SUM(job_count)", "채용공고 수"),
            dashboards=[dashboard_id],
            y_axis_label="채용공고 수",
        ),
        "news_trend": timeseries_line_payload(
            slice_name="기업별 법적 뉴스 추이",
            datasource_id=news_daily_dataset["id"],
            granularity="event_date",
            groupby=["company_name"],
            metric=sql_metric("SUM(legal_score_sum)", "법적 뉴스 점수"),
            dashboards=[dashboard_id],
            y_axis_label="법적 뉴스 점수",
        ),
        "job_detail": table_chart_payload(
            slice_name="최근 채용 원본 데이터",
            datasource_id=job_detail_dataset["id"],
            columns=["company_name", "source", "title", "posted_at", "closed_at", "url"],
            dashboards=[dashboard_id],
            order_by_cols=['["posted_at", true]'],
            row_limit=100,
        ),
        "news_detail": table_chart_payload(
            slice_name="최근 뉴스 원본 데이터",
            datasource_id=news_detail_dataset["id"],
            columns=[
                "company_name",
                "source",
                "title",
                "legal_score",
                "keyword_hits",
                "pub_date",
                "link",
            ],
            dashboards=[dashboard_id],
            order_by_cols=['["pub_date", true]'],
            row_limit=100,
        ),
    }

    for key, payload in chart_payloads.items():
        client.upsert_chart(payload)
        print(f"Chart ready: {payload['slice_name']}")

    charts_by_name = {chart["slice_name"]: chart for chart in client.list_charts()}
    charts = {
        "monitor_count": charts_by_name["모니터링 기업 수"],
        "watch_count": charts_by_name["주의 이상 기업 수"],
        "risk_count": charts_by_name["위험 기업 수"],
        "open_alert_count": charts_by_name["오픈 경보 수"],
        "status_summary": charts_by_name["기업 상태 요약"],
        "status_evidence": charts_by_name["판단 근거 지표"],
        "job_trend": charts_by_name["기업별 채용 추이"],
        "news_trend": charts_by_name["기업별 법적 뉴스 추이"],
        "job_detail": charts_by_name["최근 채용 원본 데이터"],
        "news_detail": charts_by_name["최근 뉴스 원본 데이터"],
    }

    layout = build_layout(charts)
    json_metadata = {
        "native_filter_configuration": build_native_filters(charts, company_status_dataset),
    }

    client.update_dashboard(
        dashboard_id,
        {
            "dashboard_title": DASHBOARD_TITLE,
            "slug": DASHBOARD_SLUG,
            "published": True,
            "position_json": json.dumps(layout, ensure_ascii=False),
            "json_metadata": json.dumps(json_metadata, ensure_ascii=False),
            "css": "",
        },
    )
    print(f"Dashboard updated: id={dashboard_id}")
    print(f"Dashboard URL: {args.base_url.rstrip('/')}/superset/dashboard/{DASHBOARD_SLUG}/")


if __name__ == "__main__":
    main()
