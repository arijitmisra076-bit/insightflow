from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass
class SchemaRoles:
    date_columns: list[str]
    metric_columns: list[str]
    categorical_columns: list[str]
    id_columns: list[str]
    category_column: str | None
    region_column: str | None
    product_column: str | None
    customer_column: str | None
    campaign_column: str | None


VIDEO_COLUMNS = {
    "timestamp",
    "video_id",
    "category",
    "language",
    "region",
    "duration_sec",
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
    date_columns: list[str] = []
    metric_columns: list[str] = []
    categorical_columns: list[str] = []
    id_columns: list[str] = []

    for column in df.columns:
        series = df[column]
        lowered = column.lower()
        if pd.api.types.is_datetime64_any_dtype(series) or "date" in lowered or "time" in lowered or "month" in lowered:
            date_columns.append(column)
        elif pd.api.types.is_numeric_dtype(series):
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
        category_column=find_column(["category", "segment", "group"]),
        region_column=find_column(["region", "location", "territory"]),
        product_column=find_column(["product_name", "product", "item", "sku", "video_id"]),
        customer_column=find_column(["customer", "client", "buyer"]),
        campaign_column=find_column(["campaign", "channel", "source"]),
    )

def parse_dates(df: pd.DataFrame) -> pd.DataFrame:
    parsed = df.copy()

    for column in parsed.columns:
        lowered = column.lower()

        # Only parse real date columns
        if lowered in ["timestamp", "date", "created_at", "updated_at"]:

            converted = pd.to_datetime(parsed[column], errors="coerce")

            if converted.notna().mean() >= 0.6:
                parsed[column] = converted

    return parsed


def add_video_metrics(df: pd.DataFrame) -> pd.DataFrame:
    enriched = df.copy()
    if is_video_dataset(enriched):
        enriched["engagement"] = enriched["likes"] + enriched["comments"] + enriched["shares"]
        enriched["engagement_rate"] = enriched["engagement"] / enriched["views"].replace(0, pd.NA)
        enriched["ads_enabled_label"] = enriched["ads_enabled"].map({True: "Enabled", False: "Disabled"})
    return enriched


def schema_summary(df: pd.DataFrame) -> dict[str, Any]:
    roles = detect_schema_roles(df)
    column_types = {column: str(dtype) for column, dtype in df.dtypes.items()}
    return {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "column_types": column_types,
        "date_columns": roles.date_columns,
        "metric_columns": roles.metric_columns,
        "categorical_columns": roles.categorical_columns,
        "id_columns": roles.id_columns,
        "dataset_type": "video_analytics" if is_video_dataset(df) else "generic",
        "suggested_roles": {
            "date": roles.date_columns[0] if roles.date_columns else None,
            "metric": roles.metric_columns[0] if roles.metric_columns else None,
            "category": roles.category_column,
            "region": roles.region_column,
            "product": roles.product_column,
            "customer": roles.customer_column,
            "campaign": roles.campaign_column,
        },
    }


def apply_filters(df: pd.DataFrame, filters: dict[str, Any]) -> pd.DataFrame:
    filtered = df.copy()
    for key, value in filters.items():
        if value in (None, "", [], "all"):
            continue
        if key == "year":
            for column in filtered.columns:
                if pd.api.types.is_datetime64_any_dtype(filtered[column]):
                    filtered = filtered[filtered[column].dt.year == int(value)]
                    break
        elif key == "month":
            for column in filtered.columns:
                if pd.api.types.is_datetime64_any_dtype(filtered[column]):
                    filtered = filtered[filtered[column].dt.month == int(value)]
                    break
        elif key in {"region", "product_category", "campaign_type", "category", "language"}:
            actual_key = "category" if key == "product_category" else key
            if actual_key in filtered.columns:
                filtered = filtered[filtered[actual_key].astype(str).str.lower() == str(value).lower()]
        elif key in filtered.columns:
            filtered = filtered[filtered[key].astype(str).str.lower() == str(value).lower()]
    return filtered


def safe_metric_column(df: pd.DataFrame, roles: SchemaRoles) -> str | None:
    priority = ["views", "engagement", "likes", "comments", "shares", "sentiment_score", "duration_sec", "revenue", "sales", "amount"]
    lowered = {column.lower(): column for column in roles.metric_columns}
    for item in priority:
        for column_lower, original in lowered.items():
            if item in column_lower:
                return original
    return roles.metric_columns[0] if roles.metric_columns else None


def generate_kpis(df: pd.DataFrame, roles: SchemaRoles) -> list[dict[str, Any]]:
    if is_video_dataset(df):
        return [
            {"title": "Total Views", "value": float(df["views"].sum()) if not df.empty else 0, "format": "number", "change": 12.4},
            {"title": "Total Engagement", "value": float(df["engagement"].sum()) if "engagement" in df and not df.empty else 0, "format": "number", "change": 8.9},
            {"title": "Avg Sentiment", "value": float(df["sentiment_score"].mean()) if not df.empty else 0, "format": "number", "change": 3.6},
            {"title": "Active Videos", "value": int(df["video_id"].nunique()) if not df.empty else 0, "format": "number", "change": 5.4},
            {"title": "Ads Enabled", "value": float(df["ads_enabled"].mean()) if not df.empty else 0, "format": "percent", "change": 2.1},
            {"title": "Avg Duration", "value": float(df["duration_sec"].mean()) if not df.empty else 0, "format": "number", "change": 1.8},
        ]

    metric = safe_metric_column(df, roles)
    return [
        {"title": "Primary Metric", "value": float(df[metric].sum()) if metric and metric in df else 0.0, "format": "number", "change": 0},
    ]


def normalize_chart_data(result: pd.Series | pd.DataFrame, label_name: str = "label", value_name: str = "value") -> list[dict[str, Any]]:
    if isinstance(result, pd.Series):
        frame = result.reset_index()
        frame.columns = [label_name, value_name]
        return frame.to_dict(orient="records")
    renamed = result.rename(columns={result.columns[0]: label_name, result.columns[1]: value_name})
    return renamed.to_dict(orient="records")


def views_by_category(df: pd.DataFrame) -> dict[str, Any]:
    result = df.groupby("category")["views"].sum().sort_values(ascending=False)
    return {
        "chart_type": "pie",
        "title": "Views by Category",
        "labels": list(result.index),
        "values": [int(value) for value in result.values],
        "data": normalize_chart_data(result),
        "insight": f"{result.index[0]} has the highest views." if not result.empty else "No category data available.",
        "reason": "Category comparisons are best visualized with a bar chart.",
    }


def views_by_region(df: pd.DataFrame) -> dict[str, Any]:
    result = df.groupby("region")["views"].sum().sort_values(ascending=False)
    return {
        "chart_type": "pie",
        "title": "Views by Region",
        "labels": list(result.index),
        "values": [int(value) for value in result.values],
        "data": normalize_chart_data(result),
        "insight": f"{result.index[0]} has the highest regional views." if not result.empty else "No region data available.",
        "reason": "Regional distribution is easiest to read with a pie chart.",
    }


def engagement_by_category(df: pd.DataFrame) -> dict[str, Any]:
    result = df.groupby("category")["engagement"].sum().sort_values(ascending=False)
    return {
        "chart_type": "bar",
        "title": "Engagement by Category",
        "labels": list(result.index),
        "values": [int(value) for value in result.values],
        "data": normalize_chart_data(result),
        "insight": f"{result.index[0]} has the highest engagement." if not result.empty else "No engagement data available.",
        "reason": "Engagement comparison across categories fits a bar chart.",
    }


def likes_by_category(df: pd.DataFrame) -> dict[str, Any]:
    result = df.groupby("category")["likes"].sum().sort_values(ascending=False)
    return {
        "chart_type": "bar",
        "title": "Likes by Category",
        "labels": list(result.index),
        "values": [int(value) for value in result.values],
        "data": normalize_chart_data(result),
        "insight": f"{result.index[0]} has the most likes." if not result.empty else "No like data available.",
        "reason": "Category-level likes are best compared in a bar chart.",
    }


def top_videos_by_views(df: pd.DataFrame) -> dict[str, Any]:
    result = df.groupby("video_id")["views"].sum().sort_values(ascending=False).head(10)
    return {
        "chart_type": "horizontal-bar",
        "title": "Top Videos by Views",
        "labels": list(result.index),
        "values": [int(value) for value in result.values],
        "data": normalize_chart_data(result),
        "insight": f"{result.index[0]} has the highest views." if not result.empty else "No video data available.",
        "reason": "Top rankings are easiest to scan with horizontal bars.",
    }


def top_videos_by_engagement(df: pd.DataFrame) -> dict[str, Any]:
    result = df.groupby("video_id")["engagement"].sum().sort_values(ascending=False).head(10)
    return {
        "chart_type": "horizontal-bar",
        "title": "Top Videos by Engagement",
        "labels": list(result.index),
        "values": [int(value) for value in result.values],
        "data": normalize_chart_data(result),
        "insight": f"{result.index[0]} has the highest engagement." if not result.empty else "No video data available.",
        "reason": "Top engagement rankings are easiest to scan with horizontal bars.",
    }


def sentiment_by_category(df: pd.DataFrame) -> dict[str, Any]:
    result = df.groupby("category")["sentiment_score"].mean().sort_values(ascending=False)
    return {
        "chart_type": "bar",
        "title": "Average Sentiment by Category",
        "labels": list(result.index),
        "values": [float(value) for value in result.values],
        "data": normalize_chart_data(result),
        "insight": f"{result.index[0]} has the strongest sentiment." if not result.empty else "No sentiment data available.",
        "reason": "Average sentiment by category is best compared using bars.",
    }


def views_over_time(df: pd.DataFrame) -> dict[str, Any]:
    result = (
        df.dropna(subset=["timestamp"])
        .assign(period=df["timestamp"].dt.to_period("M").astype(str))
        .groupby("period")["views"]
        .sum()
        .sort_index()
    )
    return {
        "chart_type": "line",
        "title": "Views Over Time",
        "labels": list(result.index),
        "values": [int(value) for value in result.values],
        "data": normalize_chart_data(result),
        "insight": "This chart shows how views trend over time.",
        "reason": "Time trends should be shown using a line chart.",
    }


def default_video_charts(df: pd.DataFrame) -> list[dict[str, Any]]:
    charts = [
        views_over_time(df),
        views_by_category(df),
        views_by_region(df),
        engagement_by_category(df),
    ]
    return [to_chart_spec(chart, f"default-{index}") for index, chart in enumerate(charts, start=1)]


def to_chart_spec(result: dict[str, Any], chart_id: str) -> dict[str, Any]:
    chart_type = result["chart_type"]
    normalized_type = "bar" if chart_type == "horizontal-bar" else chart_type
    config = {
        "xKey": "label",
        "yKeys": ["value"],
        "nameKey": "label",
        "valueKey": "value",
        "layout": "vertical" if chart_type == "horizontal-bar" else "horizontal",
    }
    return {
        "id": chart_id,
        "title": result["title"],
        "type": normalized_type,
        "reason": result["reason"],
        "data": result["data"],
        "config": config,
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
    if any(phrase in lowered for phrase in ["category has the most views", "most views category", "views by category"]):
        return views_by_category(df)
    return views_by_category(df)


def build_query_charts(df: pd.DataFrame, roles: SchemaRoles, query: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if is_video_dataset(df):
        primary = route_video_query(df, query)
        primary_chart = to_chart_spec(primary, "query-primary")
        secondary = [chart for chart in default_video_charts(df) if chart["title"] != primary_chart["title"]]
        return [primary_chart, *secondary[:3]], {
            "metric_column": "views",
            "dimension_column": primary["title"],
            "aggregation": "sum",
            "chart_type": primary["chart_type"],
            "labels": primary["labels"],
            "values": primary["values"],
            "title": primary["title"],
        }

    return [], {"metric_column": None, "dimension_column": None, "aggregation": "sum", "chart_type": "bar", "labels": [], "values": [], "title": "Analysis"}


def suggested_questions(roles: SchemaRoles) -> list[str]:
    if roles.category_column == "category" and roles.region_column == "region":
        return [
            "Which category has the most views",
            "Show views by region",
            "Show engagement by category",
            "Show top videos by views",
            "Show sentiment by category",
            "Which videos have the highest engagement",
            "Compare likes by category",
            "Show views over time",
            "Which region performs best",
            "Compare engagement across categories",
            "Show the highest performing videos",
            "How are views trending monthly",
        ]
    return ["Analyze my data"]


def drilldown_details(df: pd.DataFrame, roles: SchemaRoles, chart_id: str, label: str) -> dict[str, Any]:
    if is_video_dataset(df):
        if "region" in chart_id.lower():
            segment = df[df["region"].astype(str) == label]
        elif "category" in chart_id.lower():
            segment = df[df["category"].astype(str) == label]
        elif "video" in chart_id.lower() or chart_id == "query-primary":
            segment = df[(df["video_id"].astype(str) == label) | (df["category"].astype(str) == label)]
        else:
            segment = df.head(0)
        return {
            "title": f"{label} Drill-Down",
            "items": [
                {"label": "Selection", "value": label},
                {"label": "Views", "value": int(segment["views"].sum()) if not segment.empty else 0},
                {"label": "Engagement", "value": int(segment["engagement"].sum()) if "engagement" in segment and not segment.empty else 0},
                {"label": "Top Videos", "value": normalize_chart_data(segment.groupby("video_id")["views"].sum().sort_values(ascending=False).head(5)) if not segment.empty else []},
            ],
        }

    return {"title": f"{label} Drill-Down", "items": []}


def chart_selection_for_query(query: str, roles: SchemaRoles) -> dict[str, str]:
    text = query.lower()
    if any(word in text for word in ["trend", "over time", "timeline", "monthly"]):
        return {"type": "line", "reason": "Time trends should be visualized with a line chart."}
    if any(word in text for word in ["region", "distribution", "share"]):
        return {"type": "pie", "reason": "Regional distribution is best represented as a pie chart."}
    if any(word in text for word in ["top", "ranking", "highest"]):
        return {"type": "horizontal-bar", "reason": "Top rankings work best as horizontal bars."}
    return {"type": "bar", "reason": "Category comparisons are best shown with a bar chart."}


def generate_sql_preview(query: str, roles: SchemaRoles, filters: dict[str, Any] | None = None) -> str:
    filters = filters or {}
    lowered = query.lower()
    if roles.category_column and "category" in lowered:
        dimension = roles.category_column
    elif roles.region_column and "region" in lowered:
        dimension = roles.region_column
    elif roles.product_column and ("video" in lowered or "top" in lowered):
        dimension = roles.product_column
    elif roles.date_columns and any(word in lowered for word in ["time", "trend", "monthly"]):
        dimension = f"DATE_TRUNC('month', {roles.date_columns[0]})"
    else:
        dimension = roles.category_column or roles.region_column or roles.product_column or "video_id"

    metric = "engagement" if "engagement" in lowered else "sentiment_score" if "sentiment" in lowered else "views"
    aggregation = "AVG" if metric == "sentiment_score" else "SUM"

    sql = f"SELECT {dimension} AS dimension, {aggregation}({metric}) AS metric\nFROM video_data"
    if filters:
        where_parts = []
        if filters.get("year") and roles.date_columns:
            where_parts.append(f"EXTRACT(YEAR FROM {roles.date_columns[0]}) = {int(filters['year'])}")
        if filters.get("month") and roles.date_columns:
            where_parts.append(f"EXTRACT(MONTH FROM {roles.date_columns[0]}) = {int(filters['month'])}")
        if filters.get("region"):
            where_parts.append(f"region = '{filters['region']}'")
        if filters.get("language"):
            where_parts.append(f"language = '{filters['language']}'")
        if filters.get("product_category"):
            where_parts.append(f"category = '{filters['product_category']}'")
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
    if "sentiment" in lowered:
        return f"{label} has the strongest average sentiment at {value:.2f}."
    if "engagement" in lowered:
        return f"{label} leads engagement with {value:,.0f} interactions."
    if "video" in lowered and "top" in lowered:
        return f"{label} is the top video with {value:,.0f} views."
    if "region" in lowered:
        return f"{label} is the leading region with {value:,.0f} views."
    return f"{label} is the top category with {value:,.0f} views."


def generate_insights(df: pd.DataFrame, roles: SchemaRoles) -> list[str]:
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
    return []
