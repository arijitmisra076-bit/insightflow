from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

import google.generativeai as genai

from query_engine import SchemaRoles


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
    current_year = datetime.now().year
    if "last year" in lowered:
        filters["year"] = current_year - 1
    if "this year" in lowered:
        filters["year"] = current_year

    month_names = [
        "january",
        "february",
        "march",
        "april",
        "may",
        "june",
        "july",
        "august",
        "september",
        "october",
        "november",
        "december",
    ]
    for month_index, month_name in enumerate(month_names, start=1):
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


def explain_dashboard(query: str, roles: SchemaRoles) -> dict[str, str]:
    lowered = query.lower()
    if "trend" in lowered or "time" in lowered or "monthly" in lowered:
        chart_type = "Line Chart"
        reason = "Time-based analysis is best shown as a line chart."
    elif "region" in lowered:
        chart_type = "Pie Chart"
        reason = "Regional distribution is easy to compare with a pie chart."
    elif "video" in lowered and ("top" in lowered or "highest" in lowered):
        chart_type = "Bar Chart"
        reason = "Ranked video comparisons work well with bar charts."
    else:
        chart_type = "Bar Chart"
        reason = "Category comparisons are stable and readable in a bar chart."

    return {
        "query_interpreted_as": query,
        "selected_visualization": chart_type,
        "reason": reason,
    }
