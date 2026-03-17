from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import google.generativeai as genai
import pandas as pd

from query_engine import SchemaRoles, chart_selection_for_query, safe_metric_column


def load_local_env() -> None:
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


load_local_env()

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")


def gemini_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None
    genai.configure(api_key=api_key)
    return genai.GenerativeModel(GEMINI_MODEL)


def rule_based_intent(query: str, schema: dict[str, Any]) -> dict[str, Any]:
    lowered = query.lower()
    filters: dict[str, Any] = {}
    if "last year" in lowered:
        filters["year"] = pd.Timestamp.utcnow().year - 1
    if "this year" in lowered:
        filters["year"] = pd.Timestamp.utcnow().year
    for month_index, month_name in enumerate(
        ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"],
        start=1,
    ):
        if month_name in lowered:
            filters["month"] = month_index
            break

    return {
        "intent": "analysis",
        "metrics": schema.get("metric_columns", [])[:2],
        "dimensions": schema.get("categorical_columns", [])[:2],
        "filters": filters,
        "follow_up": any(word in lowered for word in ["now", "only", "filter", "show top", "top 5"]),
    }


def detect_query_intent(query: str, schema: dict[str, Any]) -> dict[str, Any]:
    model = gemini_client()
    if not model:
        return rule_based_intent(query, schema)

    prompt = f"""
You are an analytics intent parser.
Return compact JSON with keys:
intent, metrics, dimensions, filters, follow_up.

User query:
{query}

Dataset schema:
{json.dumps(schema, default=str)}
"""
    try:
        response = model.generate_content(prompt)
        text = response.text.strip()
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1])
    except Exception:
        pass
    return rule_based_intent(query, schema)


def query_supported(query: str, schema: dict[str, Any]) -> tuple[bool, str | None]:
    lowered = query.lower()
    known_columns = " ".join(column.lower() for column in schema.get("column_types", {}).keys())
    requested_keywords = [
        "views",
        "likes",
        "comments",
        "shares",
        "engagement",
        "sentiment",
        "language",
        "region",
        "category",
        "video",
        "revenue",
        "sales",
        "roi",
        "customer",
        "product",
        "campaign",
        "open rate",
        "conversion",
        "ctr",
        "ctor",
    ]
    for keyword in requested_keywords:
        if keyword in lowered and keyword.replace(" ", "_") not in known_columns and keyword not in known_columns:
            if keyword not in {"sales", "customer", "video", "views", "likes", "comments", "shares", "engagement", "sentiment", "category", "region", "language"}:
                return False, "This dataset does not contain the requested information."
    return True, None


def generate_insights(df: pd.DataFrame, roles: SchemaRoles) -> list[str]:
    insights: list[str] = []
    metric = safe_metric_column(df, roles)
    if metric and roles.date_columns and not df.empty:
        quarterly = (
            df.dropna(subset=[roles.date_columns[0]])
            .assign(period=df[roles.date_columns[0]].dt.to_period("Q").astype(str))
            .groupby("period")[metric]
            .sum()
            .sort_index()
        )
        if len(quarterly) >= 2 and quarterly.iloc[-2] != 0:
            growth = ((quarterly.iloc[-1] - quarterly.iloc[-2]) / quarterly.iloc[-2]) * 100
            insights.append(f"Revenue changed {growth:.0f} percent compared to the previous quarter.")

    if roles.product_column and metric and not df.empty:
        product = df.groupby(roles.product_column)[metric].sum().sort_values(ascending=False)
        if not product.empty:
            insights.append(f"{product.index[0]} generated the highest revenue.")

    if roles.region_column and metric and not df.empty:
        region = df.groupby(roles.region_column)[metric].sum().sort_values(ascending=False)
        if not region.empty and region.sum() > 0:
            share = (region.iloc[0] / region.sum()) * 100
            insights.append(f"{region.index[0]} region contributes {share:.0f} percent of total revenue.")

    if roles.date_columns and not df.empty:
        month_name = (
            df.dropna(subset=[roles.date_columns[0]])
            .assign(month=df[roles.date_columns[0]].dt.month_name())
            .groupby("month")
            .size()
            .sort_values(ascending=False)
        )
        if not month_name.empty:
            insights.append(f"Customer purchases peak in {month_name.index[0]}.")

    return insights[:4]


def explain_dashboard(query: str, roles: SchemaRoles) -> dict[str, str]:
    selection = chart_selection_for_query(query, roles)
    return {
        "query_interpreted_as": query,
        "selected_visualization": f'{selection["type"].title()} Chart',
        "reason": selection["reason"],
    }
