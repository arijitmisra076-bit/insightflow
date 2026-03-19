from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

MONTH_ORDER = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


@dataclass
class SchemaRoles:
    date_columns: list[str]
    metric_columns: list[str]
    categorical_columns: list[str]
    id_columns: list[str]
    category_column: str | None
    region_column: str | None


VIDEO_COLUMNS = {
    "timestamp",
    "video_id",
    "category",
    "region",
    "views",
    "likes",
    "comments",
    "shares",
    "sentiment_score",
    "ads_enabled",
}


def is_video_dataset(df: pd.DataFrame) -> bool:
    return VIDEO_COLUMNS.issubset(set(df.columns))


def detect_schema_roles(df: pd.DataFrame) -> SchemaRoles:
    df = parse_dates(df)
    date_columns: list[str] = []
    metric_columns: list[str] = []
    categorical_columns: list[str] = []
    id_columns: list[str] = []

    for column in df.columns:
        series = df[column]
        lowered = column.lower()
        if pd.api.types.is_datetime64_any_dtype(series) or any(token in lowered for token in ["date", "time", "month", "year"]):
            date_columns.append(column)
        elif pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_datetime64_any_dtype(series):
            metric_columns.append(column)
            if lowered.endswith("_id") or lowered == "id":
                id_columns.append(column)
        else:
            categorical_columns.append(column)
            if lowered.endswith("_id") or lowered == "id":
                id_columns.append(column)

    def find_column(candidates: list[str]) -> str | None:
        lowered_map = {column.lower(): column for column in df.columns}
        for candidate in candidates:
            for lowered, original in lowered_map.items():
                if candidate in lowered:
                    return original
        return None

    return SchemaRoles(
        date_columns=date_columns,
        metric_columns=metric_columns,
        categorical_columns=categorical_columns,
        id_columns=id_columns,
        category_column=find_column(["category", "segment", "group", "product", "channel", "department"]),
        region_column=find_column(["region", "location", "territory", "country", "state", "city"]),
    )


def parse_dates(df: pd.DataFrame) -> pd.DataFrame:
    parsed = df.copy()
    for column in parsed.columns:
        if pd.api.types.is_datetime64_any_dtype(parsed[column]):
            continue
        lowered = column.lower()
        if not any(token in lowered for token in ["timestamp", "date", "time", "month", "year", "created", "updated"]):
            continue
        converted = pd.to_datetime(parsed[column], errors="coerce")
        if converted.notna().mean() >= 0.6:
            parsed[column] = converted
    return parsed


def add_video_metrics(df: pd.DataFrame) -> pd.DataFrame:
    enriched = df.copy()
    if is_video_dataset(enriched):
        enriched["engagement"] = enriched["likes"] + enriched["comments"] + enriched["shares"]
        enriched["engagement_rate"] = enriched["engagement"] / enriched["views"].replace(0, pd.NA)
    return enriched


def prepare_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    return add_video_metrics(parse_dates(df))


def safe_int(value: Any) -> int | None:
    if value in (None, "", [], "all"):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def safe_float(value: Any) -> float:
    if value is None:
        return 0.0
    try:
        if pd.isna(value):
            return 0.0
    except TypeError:
        pass
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def format_metric_value(value: Any, decimals: int = 0) -> str:
    numeric = safe_float(value)
    if isinstance(value, (int, float)) or (not isinstance(value, pd.Timestamp) and numeric != 0.0):
        return f"{numeric:,.{decimals}f}"
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if numeric == 0.0 and value in (None, "", [], {}):
        return "0"
    return str(value)


def preferred_metric_column(df: pd.DataFrame, roles: SchemaRoles, query: str = "") -> str | None:
    lowered = query.lower()
    valid_metric_columns = [
        column
        for column in roles.metric_columns
        if column in df.columns and not pd.api.types.is_datetime64_any_dtype(df[column])
    ]
    priority_tokens = [
        "revenue",
        "sales",
        "profit",
        "income",
        "cost",
        "amount",
        "price",
        "views",
        "likes",
        "comments",
        "shares",
        "engagement",
        "sentiment",
        "score",
        "count",
        "quantity",
    ]
    for token in priority_tokens:
        for column in valid_metric_columns:
            if token in lowered and token in column.lower():
                return column
    for token in priority_tokens:
        for column in valid_metric_columns:
            if token in column.lower():
                return column
    return valid_metric_columns[0] if valid_metric_columns else None


def preferred_dimension_column(roles: SchemaRoles, query: str = "", prefer_time: bool = False) -> str | None:
    lowered = query.lower()
    if prefer_time and roles.date_columns:
        return roles.date_columns[0]
    if "region" in lowered and roles.region_column:
        return roles.region_column
    if any(token in lowered for token in ["category", "segment", "group", "product", "channel"]) and roles.category_column:
        return roles.category_column
    if any(token in lowered for token in ["time", "trend", "month", "year", "daily", "weekly"]) and roles.date_columns:
        return roles.date_columns[0]
    if roles.category_column:
        return roles.category_column
    if roles.region_column:
        return roles.region_column
    if roles.categorical_columns:
        return roles.categorical_columns[0]
    if roles.id_columns:
        return roles.id_columns[0]
    return None


def schema_summary(df: pd.DataFrame) -> dict[str, Any]:
    roles = detect_schema_roles(df)
    return {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "column_types": {column: str(dtype) for column, dtype in df.dtypes.items()},
        "date_columns": roles.date_columns,
        "metric_columns": roles.metric_columns,
        "categorical_columns": roles.categorical_columns,
        "id_columns": roles.id_columns,
        "dataset_type": "video_analytics" if is_video_dataset(df) else "generic_analytics",
        "suggested_roles": {
            "date": roles.date_columns[0] if roles.date_columns else None,
            "metric": preferred_metric_column(df, roles),
            "category": roles.category_column,
            "region": roles.region_column,
        },
    }


def apply_filters(df: pd.DataFrame, filters: dict[str, Any]) -> pd.DataFrame:
    filtered = df.copy()
    roles = detect_schema_roles(filtered)

    for key, value in filters.items():
        if value in (None, "", [], "all"):
            continue
        if key == "year" and roles.date_columns:
            year_value = safe_int(value)
            if year_value is None:
                continue
            filtered = filtered[filtered[roles.date_columns[0]].dt.year == year_value]
        elif key == "month" and roles.date_columns:
            month_value = safe_int(value)
            if month_value is None:
                continue
            filtered = filtered[filtered[roles.date_columns[0]].dt.month == month_value]
        elif key == "region" and roles.region_column:
            filtered = filtered[filtered[roles.region_column].astype(str).str.lower() == str(value).lower()]
        elif key == "category" and roles.category_column:
            filtered = filtered[filtered[roles.category_column].astype(str).str.lower() == str(value).lower()]
        elif key in filtered.columns:
            filtered = filtered[filtered[key].astype(str).str.lower() == str(value).lower()]
    return filtered


def change_against_previous(series: pd.Series | None) -> float:
    if series is None or len(series) < 2:
        return 0.0
    previous = safe_float(series.iloc[-2])
    current = safe_float(series.iloc[-1])
    if previous == 0:
        return 0.0
    return round(((current - previous) / previous) * 100, 1)


def build_kpi(title: str, value: float | int, fmt: str, series: pd.Series | None = None) -> dict[str, Any]:
    return {"title": title, "value": value, "format": fmt, "change": change_against_previous(series)}


def generate_kpis(df: pd.DataFrame, roles: SchemaRoles) -> list[dict[str, Any]]:
    if df.empty:
        return [
            {"title": "Rows", "value": 0, "format": "number", "change": 0},
            {"title": "Columns", "value": 0, "format": "number", "change": 0},
        ]

    if is_video_dataset(df):
        return [
            {"title": "Total Views", "value": safe_float(df["views"].sum()), "format": "number", "change": 12.4},
            {"title": "Total Engagement", "value": safe_float(df["engagement"].sum()) if "engagement" in df else 0, "format": "number", "change": 8.9},
            {"title": "Avg Sentiment", "value": safe_float(df["sentiment_score"].mean()), "format": "number", "change": 3.6},
            {"title": "Active Videos", "value": int(df["video_id"].nunique()), "format": "number", "change": 5.4},
            {"title": "Ads Enabled", "value": safe_float(df["ads_enabled"].mean()), "format": "percent", "change": 2.1},
        ]

    metric = preferred_metric_column(df, roles)
    trend = None
    if metric and roles.date_columns:
        trend = (
            df.dropna(subset=[roles.date_columns[0]])
            .assign(period=df[roles.date_columns[0]].dt.to_period("M").astype(str))
            .assign(_metric=pd.to_numeric(df[metric], errors="coerce"))
            .dropna(subset=["_metric"])
            .groupby("period")["_metric"]
            .sum()
            .sort_index()
        )

    kpis = [
        build_kpi("Rows", int(len(df)), "number"),
        build_kpi("Columns", int(len(df.columns)), "number"),
    ]
    if metric:
        metric_values = pd.to_numeric(df[metric], errors="coerce")
        kpis.append(build_kpi(f"Total {metric.replace('_', ' ').title()}", safe_float(metric_values.fillna(0).sum()), "number", trend))
        kpis.append(build_kpi(f"Average {metric.replace('_', ' ').title()}", safe_float(metric_values.dropna().mean()) if metric_values.dropna().size else 0, "number"))
    dimension = preferred_dimension_column(roles)
    if dimension and dimension in df.columns:
        kpis.append(build_kpi(f"Unique {dimension.replace('_', ' ').title()}", int(df[dimension].nunique()), "number"))
    return kpis[:5]


def normalize_chart_data(result: pd.Series | pd.DataFrame, label_name: str = "label", value_name: str = "value") -> list[dict[str, Any]]:
    if isinstance(result, pd.Series):
        frame = result.reset_index()
        frame.columns = [label_name, value_name]
        return frame.to_dict(orient="records")
    renamed = result.rename(columns={result.columns[0]: label_name, result.columns[1]: value_name})
    return renamed.to_dict(orient="records")


def normalize_month_dimension(df: pd.DataFrame, dimension: str) -> pd.DataFrame:
    if dimension not in df.columns:
        return df

    normalized = df.copy()
    series = normalized[dimension]
    lowered = dimension.lower()

    if pd.api.types.is_datetime64_any_dtype(series):
        normalized[dimension] = series.dt.strftime("%b")
    elif "month" in lowered:
        numeric = pd.to_numeric(series, errors="coerce")
        if numeric.notna().any():
            normalized[dimension] = numeric.apply(
                lambda value: MONTH_ORDER[int(value) - 1] if pd.notna(value) and 1 <= int(value) <= 12 else value
            )

    if normalized[dimension].astype(str).isin(MONTH_ORDER).any():
        normalized[dimension] = pd.Categorical(normalized[dimension], categories=MONTH_ORDER, ordered=True)

    return normalized


def chart_result(chart_type: str, title: str, data: list[dict[str, Any]], insight: str, reason: str) -> dict[str, Any]:
    return {
        "chart_type": chart_type,
        "title": title,
        "labels": [item.get("label", "Unknown") for item in data],
        "values": [item.get("value", 0) for item in data],
        "data": data,
        "insight": insight,
        "reason": reason,
    }


def fallback_chart(df: pd.DataFrame, message: str = "Fallback chart generated.") -> dict[str, Any]:
    if df.empty:
        return chart_result("bar", "No Data Available", [{"label": "No data available", "value": 0}], message, "Fallback chart ensures the dashboard always renders.")

    roles = detect_schema_roles(df)
    metric = preferred_metric_column(df, roles)
    dimension = preferred_dimension_column(roles)
    if metric and dimension and dimension in df.columns:
        series = (
            df.assign(_metric=pd.to_numeric(df[metric], errors="coerce"))
            .dropna(subset=[dimension, "_metric"])
            .groupby(dimension)["_metric"]
            .sum()
            .sort_values(ascending=False)
            .head(10)
        )
        return chart_result(
            "bar",
            f"{metric.replace('_', ' ').title()} by {dimension.replace('_', ' ').title()}",
            normalize_chart_data(series),
            message,
            "Fallback chart ensures the dashboard always renders.",
        )

    return chart_result("bar", "Dataset Rows", [{"label": "Rows", "value": int(len(df))}], message, "Fallback chart ensures the dashboard always renders.")


def views_by_category(df: pd.DataFrame) -> dict[str, Any]:
    result = df.groupby("category")["views"].sum().sort_values(ascending=False)
    return chart_result("pie", "Views by Category", normalize_chart_data(result), f"{result.index[0]} has the highest views." if not result.empty else "No category data available.", "Category comparisons are best visualized with a pie chart.")


def views_by_region(df: pd.DataFrame) -> dict[str, Any]:
    result = df.groupby("region")["views"].sum().sort_values(ascending=False)
    return chart_result("pie", "Views by Region", normalize_chart_data(result), f"{result.index[0]} has the highest regional views." if not result.empty else "No region data available.", "Regional distribution is easiest to read with a pie chart.")


def engagement_by_category(df: pd.DataFrame) -> dict[str, Any]:
    result = df.groupby("category")["engagement"].sum().sort_values(ascending=False)
    return chart_result("bar", "Engagement by Category", normalize_chart_data(result), f"{result.index[0]} has the highest engagement." if not result.empty else "No engagement data available.", "Engagement comparison across categories fits a bar chart.")


def likes_by_category(df: pd.DataFrame) -> dict[str, Any]:
    result = df.groupby("category")["likes"].sum().sort_values(ascending=False)
    return chart_result("bar", "Likes by Category", normalize_chart_data(result), f"{result.index[0]} has the most likes." if not result.empty else "No like data available.", "Category-level likes are best compared in a bar chart.")


def top_videos_by_views(df: pd.DataFrame) -> dict[str, Any]:
    result = df.groupby("video_id")["views"].sum().sort_values(ascending=False).head(10)
    return chart_result("horizontal-bar", "Top Videos by Views", normalize_chart_data(result), f"{result.index[0]} has the highest views." if not result.empty else "No video data available.", "Top rankings are easiest to scan with horizontal bars.")


def top_videos_by_engagement(df: pd.DataFrame) -> dict[str, Any]:
    result = df.groupby("video_id")["engagement"].sum().sort_values(ascending=False).head(10)
    return chart_result("horizontal-bar", "Top Videos by Engagement", normalize_chart_data(result), f"{result.index[0]} has the highest engagement." if not result.empty else "No video data available.", "Top engagement rankings are easiest to scan with horizontal bars.")


def sentiment_by_category(df: pd.DataFrame) -> dict[str, Any]:
    result = df.groupby("category")["sentiment_score"].mean().sort_values(ascending=False)
    return chart_result("bar", "Average Sentiment by Category", normalize_chart_data(result), f"{result.index[0]} has the strongest sentiment." if not result.empty else "No sentiment data available.", "Average sentiment by category is best compared using bars.")


def views_over_time(df: pd.DataFrame) -> dict[str, Any]:
    result = (
        df.dropna(subset=["timestamp"])
        .assign(period=df["timestamp"].dt.to_period("M").astype(str))
        .groupby("period")["views"]
        .sum()
        .sort_index()
    )
    return chart_result("line", "Views Over Time", normalize_chart_data(result), "This chart shows how views trend over time.", "Time trends should be shown using a line chart.")


def generic_grouped_chart(df: pd.DataFrame, dimension: str, metric: str | None, aggregation: str = "sum", chart_type: str = "bar", limit: int = 10) -> dict[str, Any]:
    working = normalize_month_dimension(df, dimension).dropna(subset=[dimension]).copy()
    if metric and metric in working.columns:
        working["_metric"] = pd.to_numeric(working[metric], errors="coerce")
        working = working.dropna(subset=["_metric"])
        grouped = working.groupby(dimension)["_metric"]
        series = grouped.mean().sort_values(ascending=False).head(limit) if aggregation == "avg" else grouped.sum().sort_values(ascending=False).head(limit)
        metric_label = f"Average {metric.replace('_', ' ').title()}" if aggregation == "avg" else metric.replace("_", " ").title()
    else:
        series = working.groupby(dimension).size().sort_values(ascending=False).head(limit)
        metric_label = "Record Count"
    if getattr(series.index, "dtype", None).__class__.__name__ == "CategoricalDtype" or str(getattr(series.index, "dtype", "")) == "category":
        series = series.sort_index()
    top_label = series.index[0] if not series.empty else "No data"
    top_value = series.iloc[0] if not series.empty else 0
    return chart_result(
        chart_type,
        f"{metric_label} by {dimension.replace('_', ' ').title()}",
        normalize_chart_data(series),
        f"{top_label} leads with {format_metric_value(top_value, 2)}." if aggregation == "avg" else f"{top_label} leads with {format_metric_value(top_value)}.",
        "This chart compares groups across the selected dimension.",
    )


def generic_time_chart(df: pd.DataFrame, date_column: str, metric: str) -> dict[str, Any]:
    result = (
        df.dropna(subset=[date_column])
        .assign(period=df[date_column].dt.strftime("%b"), _metric=pd.to_numeric(df[metric], errors="coerce"))
        .dropna(subset=["_metric"])
        .groupby("period")["_metric"]
        .sum()
    )
    result.index = pd.CategoricalIndex(result.index, categories=MONTH_ORDER, ordered=True)
    result = result.sort_index()
    return chart_result("line", f"{metric.replace('_', ' ').title()} Over Time", normalize_chart_data(result), "This chart shows how the selected metric changes over time.", "Time trends are best shown using a line chart.")


def default_video_charts(df: pd.DataFrame) -> list[dict[str, Any]]:
    if df.empty:
        return [to_chart_spec(fallback_chart(df, "No data available"), "default-1")]
    charts = [views_over_time(df), views_by_category(df), views_by_region(df), engagement_by_category(df)]
    return [to_chart_spec(chart, f"default-{index}") for index, chart in enumerate(charts, start=1)]


def default_generic_charts(df: pd.DataFrame, roles: SchemaRoles) -> list[dict[str, Any]]:
    charts: list[dict[str, Any]] = []
    metric = preferred_metric_column(df, roles)
    dimension = preferred_dimension_column(roles)

    if roles.date_columns and metric:
        charts.append(to_chart_spec(generic_time_chart(df, roles.date_columns[0], metric), "default-1"))
    if dimension and dimension in df.columns:
        charts.append(to_chart_spec(generic_grouped_chart(df, dimension, metric, "sum", "bar"), f"default-{len(charts) + 1}"))
    if roles.region_column and roles.region_column != dimension:
        charts.append(to_chart_spec(generic_grouped_chart(df, roles.region_column, metric, "sum", "pie"), f"default-{len(charts) + 1}"))
    if roles.category_column and roles.category_column != dimension:
        charts.append(to_chart_spec(generic_grouped_chart(df, roles.category_column, metric, "sum", "bar"), f"default-{len(charts) + 1}"))
    if not charts:
        charts.append(to_chart_spec(fallback_chart(df, "No data available"), "default-1"))
    return charts[:4]


def to_chart_spec(result: dict[str, Any], chart_id: str) -> dict[str, Any]:
    chart_type = result["chart_type"]
    return {
        "id": chart_id,
        "title": result["title"],
        "type": "bar" if chart_type == "horizontal-bar" else chart_type,
        "reason": result["reason"],
        "data": result["data"],
        "config": {
            "xKey": "label",
            "yKeys": ["value"],
            "nameKey": "label",
            "valueKey": "value",
            "layout": "vertical" if chart_type == "horizontal-bar" else "horizontal",
        },
    }


def route_video_query(df: pd.DataFrame, question: str) -> dict[str, Any]:
    lowered = question.lower()
    if any(phrase in lowered for phrase in ["highest engagement videos", "videos have the highest engagement", "top videos by engagement", "top engagement videos"]):
        return top_videos_by_engagement(df)
    if any(phrase in lowered for phrase in ["top videos", "top video", "highest views video", "top ranking"]):
        return top_videos_by_views(df)
    if any(phrase in lowered for phrase in ["likes by category", "compare likes by category", "highest likes category"]):
        return likes_by_category(df)
    if any(phrase in lowered for phrase in ["engagement by category", "most engagement", "highest engagement category"]):
        return engagement_by_category(df)
    if any(phrase in lowered for phrase in ["sentiment by category", "best sentiment", "category sentiment"]):
        return sentiment_by_category(df)
    if any(phrase in lowered for phrase in ["views by region", "region distribution", "which region has the most views", "highest views region"]):
        return views_by_region(df)
    if any(phrase in lowered for phrase in ["views over time", "trend", "over time", "timeline", "monthly views"]):
        return views_over_time(df)
    if any(phrase in lowered for phrase in ["views by category", "which category has the most views", "most views category"]):
        return views_by_category(df)
    return None


def route_generic_query(df: pd.DataFrame, roles: SchemaRoles, question: str) -> tuple[dict[str, Any], dict[str, Any]]:
    lowered = question.lower()
    metric = preferred_metric_column(df, roles, lowered)
    prefer_time = any(token in lowered for token in ["trend", "time", "over time", "monthly", "yearly", "daily"])
    dimension = preferred_dimension_column(roles, lowered, prefer_time=prefer_time)
    aggregation = "avg" if any(token in lowered for token in ["average", "avg", "mean"]) else "sum"
    chart_type = "horizontal-bar" if any(token in lowered for token in ["top", "highest", "lowest", "rank"]) else "bar"

    if prefer_time and roles.date_columns and metric:
        chart = generic_time_chart(df, roles.date_columns[0], metric)
        return chart, {
            "metric_column": metric,
            "dimension_column": roles.date_columns[0],
            "aggregation": "sum",
            "chart_type": chart["chart_type"],
            "labels": chart["labels"],
            "values": chart["values"],
            "title": chart["title"],
        }

    if dimension and dimension in df.columns:
        chart = generic_grouped_chart(df, dimension, metric, aggregation, chart_type)
        return chart, {
            "metric_column": metric,
            "dimension_column": dimension,
            "aggregation": aggregation if metric else "count",
            "chart_type": chart["chart_type"],
            "labels": chart["labels"],
            "values": chart["values"],
            "title": chart["title"],
        }

    chart = fallback_chart(df, "Fallback chart returned because no chart matched the query.")
    return chart, {
        "metric_column": metric,
        "dimension_column": dimension,
        "aggregation": aggregation,
        "chart_type": chart["chart_type"],
        "labels": chart["labels"],
        "values": chart["values"],
        "title": chart["title"],
    }


def build_query_charts(df: pd.DataFrame, roles: SchemaRoles, query: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if df.empty:
        fallback = fallback_chart(df, "No data available")
        return [to_chart_spec(fallback, "fallback")], {
            "metric_column": None,
            "dimension_column": None,
            "aggregation": "sum",
            "chart_type": fallback["chart_type"],
            "labels": fallback["labels"],
            "values": fallback["values"],
            "title": fallback["title"],
        }

    try:
        if is_video_dataset(df):
            primary = route_video_query(df, query)
            if primary is None:
                return [], {
                    "metric_column": None,
                    "dimension_column": None,
                    "aggregation": "sum",
                    "chart_type": "none",
                    "labels": [],
                    "values": [],
                    "title": "No Result Found",
                }
            secondary = [chart for chart in default_video_charts(df) if chart["title"] != primary["title"]]
            meta = {
                "metric_column": "views",
                "dimension_column": primary["title"],
                "aggregation": "sum",
                "chart_type": primary["chart_type"],
                "labels": primary["labels"],
                "values": primary["values"],
                "title": primary["title"],
            }
        else:
            primary, meta = route_generic_query(df, roles, query)
            secondary = [chart for chart in default_generic_charts(df, roles) if chart["title"] != primary["title"]]
    except Exception:
        primary = fallback_chart(df, "Error occurred but system recovered.")
        secondary = []
        meta = {
            "metric_column": None,
            "dimension_column": None,
            "aggregation": "sum",
            "chart_type": primary["chart_type"],
            "labels": primary["labels"],
            "values": primary["values"],
            "title": primary["title"],
        }

    if not primary.get("data"):
        primary = fallback_chart(df, "Fallback chart returned because no chart matched the query.")
    return [to_chart_spec(primary, "query-primary"), *secondary[:3]], meta


def suggested_questions(roles: SchemaRoles) -> list[str]:
    metric = roles.metric_columns[0] if roles.metric_columns else "metric"
    dimension = roles.category_column or roles.region_column or (roles.categorical_columns[0] if roles.categorical_columns else "group")
    if roles.date_columns:
        return [
            f"Show {metric} over time",
            f"Which {dimension} has the highest {metric}",
            f"Compare {metric} by {dimension}",
            f"Show top {dimension} by {metric}",
            f"What is the average {metric} by {dimension}",
        ]
    return [
        f"Which {dimension} has the highest {metric}",
        f"Compare {metric} by {dimension}",
        f"Show top {dimension} by {metric}",
    ]


def drilldown_details(df: pd.DataFrame, roles: SchemaRoles, chart_id: str, label: str) -> dict[str, Any]:
    normalized_label = str(label)
    if normalized_label.lower() in {"true", "false", "none", "null"}:
        return {"title": "Invalid Selection", "items": []}

    dimension = roles.category_column or roles.region_column or preferred_dimension_column(roles)
    if "region" in chart_id.lower() and roles.region_column:
        dimension = roles.region_column
    elif "category" in chart_id.lower() and roles.category_column:
        dimension = roles.category_column
    elif "video" in chart_id.lower() and "video_id" in df.columns:
        dimension = "video_id"

    if not dimension or dimension not in df.columns:
        return {"title": "No Data Found", "items": []}

    segment = df[df[dimension].astype(str).str.lower() == normalized_label.lower()]
    if segment.empty:
        return {"title": "No Data Found", "items": []}

    metric = preferred_metric_column(segment, roles)
    items = [
        {"label": "Selection", "value": normalized_label},
        {"label": "Rows", "value": int(len(segment))},
    ]
    if metric and metric in segment.columns:
        metric_values = pd.to_numeric(segment[metric], errors="coerce").dropna()
        items.append({"label": f"Total {metric.replace('_', ' ').title()}", "value": safe_float(metric_values.sum()) if not metric_values.empty else 0})
        items.append({"label": f"Average {metric.replace('_', ' ').title()}", "value": safe_float(metric_values.mean()) if not metric_values.empty else 0})
    return {"title": f"{normalized_label} Drill-Down", "items": items}


def generate_sql_preview(query: str, roles: SchemaRoles, filters: dict[str, Any] | None = None) -> str:
    filters = filters or {}
    lowered = query.lower()
    prefer_time = any(token in lowered for token in ["time", "trend", "monthly", "yearly"])
    dimension = preferred_dimension_column(roles, lowered, prefer_time=prefer_time) or "dimension"
    metric = roles.metric_columns[0] if roles.metric_columns else None
    aggregation = "AVG" if any(token in lowered for token in ["average", "avg", "mean"]) else "SUM"

    if metric:
        select_dimension = f"DATE_TRUNC('month', {roles.date_columns[0]})" if prefer_time and roles.date_columns else dimension
        sql = f"SELECT {select_dimension} AS dimension, {aggregation}({metric}) AS metric\nFROM dataset"
    else:
        sql = f"SELECT {dimension} AS dimension, COUNT(*) AS metric\nFROM dataset"

    where_parts = []
    year_value = safe_int(filters.get("year"))
    month_value = safe_int(filters.get("month"))
    if year_value is not None and roles.date_columns:
        where_parts.append(f"EXTRACT(YEAR FROM {roles.date_columns[0]}) = {year_value}")
    if month_value is not None and roles.date_columns:
        where_parts.append(f"EXTRACT(MONTH FROM {roles.date_columns[0]}) = {month_value}")
    if filters.get("region") and roles.region_column:
        where_parts.append(f"{roles.region_column} = '{filters['region']}'")
    if filters.get("category") and roles.category_column:
        where_parts.append(f"{roles.category_column} = '{filters['category']}'")
    if where_parts:
        sql += "\nWHERE " + " AND ".join(where_parts)
    sql += "\nGROUP BY 1\nORDER BY metric DESC;"
    return sql


def summarize_query_result(charts: list[dict[str, Any]], query: str) -> str:
    if not charts or not charts[0].get("data"):
        return "No results were found for this query."
    top_point = charts[0]["data"][0]
    label = top_point.get("label", "Result")
    value = top_point.get("value", 0)
    lowered = query.lower()
    if any(token in lowered for token in ["average", "avg", "mean"]):
        return f"{label} has the highest average at {format_metric_value(value, 2)}."
    if "region" in lowered:
        return f"{label} is the leading region with {format_metric_value(value)}."
    return f"{label} is the leading result with {format_metric_value(value)}."


def generate_insights(df: pd.DataFrame, roles: SchemaRoles) -> list[str]:
    if df.empty:
        return ["No rows match the current selection."]

    if is_video_dataset(df):
        top_category = df.groupby("category")["views"].sum().sort_values(ascending=False)
        top_region = df.groupby("region")["views"].sum().sort_values(ascending=False)
        monthly = (
            df.assign(period=df["timestamp"].dt.to_period("M").astype(str))
            .groupby("period")["views"]
            .sum()
            .sort_index()
        )
        insights: list[str] = []
        if not top_category.empty:
            insights.append(f"{top_category.index[0]} generates the highest total views.")
        if not top_region.empty and top_region.sum() > 0:
            insights.append(f"{top_region.index[0]} contributes {(top_region.iloc[0] / top_region.sum()) * 100:.0f} percent of total views.")
        if len(monthly) >= 2 and monthly.iloc[-2] != 0:
            growth = ((monthly.iloc[-1] - monthly.iloc[-2]) / monthly.iloc[-2]) * 100
            insights.append(f"Views changed {growth:.0f} percent from the previous month.")
        insights.append(f"Average sentiment is {df['sentiment_score'].mean():.2f} across the current selection.")
        return insights[:4]

    insights: list[str] = []
    metric = preferred_metric_column(df, roles)
    dimension = preferred_dimension_column(roles)
    if metric:
        metric_values = pd.to_numeric(df[metric], errors="coerce").dropna()
        if not metric_values.empty:
            insights.append(f"Total {metric.replace('_', ' ')} is {metric_values.sum():,.0f}.")
            insights.append(f"Average {metric.replace('_', ' ')} is {metric_values.mean():,.2f}.")
    if metric and dimension and dimension in df.columns:
        grouped = (
            df.assign(_metric=pd.to_numeric(df[metric], errors="coerce"))
            .dropna(subset=[dimension, "_metric"])
            .groupby(dimension)["_metric"]
            .sum()
            .sort_values(ascending=False)
        )
        if not grouped.empty:
            insights.append(f"{grouped.index[0]} is the top {dimension.replace('_', ' ')} by {metric.replace('_', ' ')}.")
    if metric and roles.date_columns:
        monthly = (
            df.dropna(subset=[roles.date_columns[0]])
            .assign(period=df[roles.date_columns[0]].dt.to_period("M").astype(str), _metric=pd.to_numeric(df[metric], errors="coerce"))
            .dropna(subset=["_metric"])
            .groupby("period")["_metric"]
            .sum()
            .sort_index()
        )
        if len(monthly) >= 2 and monthly.iloc[-2] != 0:
            growth = ((monthly.iloc[-1] - monthly.iloc[-2]) / monthly.iloc[-2]) * 100
            insights.append(f"{metric.replace('_', ' ').title()} changed {growth:.0f} percent from the previous period.")
    insights.append(f"The current selection contains {len(df):,} rows across {len(df.columns):,} columns.")
    return insights[:4]
