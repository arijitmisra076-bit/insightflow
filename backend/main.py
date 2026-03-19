from __future__ import annotations

import io
import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd
from pydantic import BaseModel
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from ai_engine import explain_dashboard
from database import Base, engine, get_db
from models import DatasetRecord
from query_engine import (
    apply_filters,
    build_query_charts,
    detect_schema_roles,
    drilldown_details,
    generate_kpis,
    generate_sql_preview,
    prepare_dataframe,
    schema_summary,
    summarize_query_result,
    suggested_questions,
    generate_insights,
)


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

app = FastAPI(title="InsightFlow API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)
logger = logging.getLogger("insightflow.api")
datasets: dict[str, dict[str, Any]] = {
    "default": {
        "dataframe": pd.DataFrame(),
        "name": "default",
    }
}


class QueryRequest(BaseModel):
    question: str = ""
    datasetId: int | None = None
    filters: dict[str, Any] = {}


QUERY_SUGGESTIONS = [
    "Show views by category",
    "Show engagement by region",
    "Show top videos",
]


def fallback_dashboard_payload(message: str) -> dict[str, Any]:
    return {
        "dataset": {"id": None, "name": "default", "filename": None, "rows": 0, "columns": 0},
        "schema": {
            "row_count": 0,
            "column_count": 0,
            "column_types": {},
            "date_columns": [],
            "metric_columns": [],
            "categorical_columns": [],
            "id_columns": [],
            "dataset_type": "generic_analytics",
            "suggested_roles": {"date": None, "metric": None, "category": None, "region": None},
        },
        "kpis": [],
        "charts": [],
        "insights": [message],
        "suggestedQuestions": [],
        "explanation": {"query_interpreted_as": "", "selected_visualization": "Bar Chart", "reason": message},
        "pipeline": [],
        "sqlPreview": "",
        "chart_type": "bar",
        "title": "Analysis",
        "labels": [],
        "values": [],
        "insight": message,
        "table": [],
        "filters": {},
    }


def fallback_query_payload(title: str, summary: str, error: str | None = None) -> dict[str, Any]:
    payload = ensure_query_payload(
        {
            "chart_type": "bar",
            "title": title,
            "data": [],
            "summary": summary,
        }
    )
    base = {
        "supported": False,
        "query": "",
        "filters": {},
        **payload,
    }
    if error:
        base["error"] = error
    return base


def invalid_query_payload(summary: str, query: str = "", filters: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "supported": False,
        "query": query,
        "filters": filters or {},
        "chart_type": "none",
        "title": "Invalid Query" if "short" in summary.lower() or "valid" in summary.lower() else "No Result Found",
        "data": [],
        "labels": [],
        "values": [],
        "summary": summary,
        "insight": summary,
        "suggestions": QUERY_SUGGESTIONS,
        "error": summary,
    }


def sync_default_dataset_state(df: pd.DataFrame | None = None, name: str = "default") -> None:
    datasets["default"] = {
        "dataframe": df.copy() if df is not None else pd.DataFrame(),
        "name": name,
    }


def default_video_dataset_path() -> Path:
    canonical_csv = DATA_DIR / "video_data.csv"
    extracted_csv = DATA_DIR / "video_data_extracted.csv"
    json_path = DATA_DIR / "video_data.json"
    if canonical_csv.exists():
        return canonical_csv
    if extracted_csv.exists():
        return extracted_csv
    return json_path


@lru_cache(maxsize=8)
def load_default_video_frame(path_str: str, modified_time: float) -> pd.DataFrame:
    path = Path(path_str)
    if path.suffix.lower() == ".json":
        frame = pd.read_json(path)
    else:
        frame = pd.read_csv(path)
    return prepare_dataframe(frame)


def load_dataframe(dataset: DatasetRecord) -> pd.DataFrame:
    path = Path(dataset.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Dataset file not found.")
    if path == default_video_dataset_path():
        return load_default_video_frame(str(path), path.stat().st_mtime).copy()
    if path.suffix.lower() == ".json":
        df = pd.read_json(path)
    elif path.suffix.lower() in {".xlsx", ".xls"}:
        df = pd.read_excel(path)
    else:
        df = pd.read_csv(path)
    return prepare_dataframe(df)


def load_dataset() -> pd.DataFrame:
    path = default_video_dataset_path()
    if not path.exists():
        raise HTTPException(status_code=500, detail="Video dataset not found.")
    if path.suffix.lower() == ".json":
        df = pd.read_json(path)
    else:
        df = pd.read_csv(path)
    return prepare_dataframe(df)


def parse_uploaded_dataframe(file: UploadFile) -> pd.DataFrame:
    filename = (file.filename or "").lower()

    if filename.endswith(".csv"):
        file.file.seek(0)
        try:
            return pd.read_csv(file.file, encoding="utf-8")
        except Exception:
            file.file.seek(0)
            try:
                return pd.read_csv(file.file, encoding="latin1")
            except Exception:
                file.file.seek(0)
                return pd.read_csv(file.file, encoding="ISO-8859-1")

    if filename.endswith(".xlsx") or filename.endswith(".xls"):
        file.file.seek(0)
        return pd.read_excel(file.file, engine="openpyxl")

    if filename.endswith(".json"):
        file.file.seek(0)
        return pd.read_json(file.file)

    raise ValueError("Unsupported file format")


def serialize_value(value: Any) -> Any:
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            return str(value)
    return value


def serialize_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {key: serialize_value(value) for key, value in record.items()}
        for record in records
    ]


def serialize_chart_specs(charts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    serialized: list[dict[str, Any]] = []
    for chart in charts:
        serialized.append(
            {
                **chart,
                "data": serialize_records(chart.get("data", [])),
            }
        )
    return serialized


def ensure_query_payload(result: dict[str, Any]) -> dict[str, Any]:
    data = result.get("data") or [{"label": "No data available", "value": 0}]
    if isinstance(data, pd.DataFrame):
        data = data.to_dict(orient="records")
    elif isinstance(data, pd.Series):
        data = data.reset_index().to_dict(orient="records")

    data = serialize_records(data)
    labels = [item.get("label", "Unknown") for item in data]
    values = [item.get("value", 0) for item in data]
    summary = result.get("summary") or result.get("insight") or "Generated insight is unavailable."

    return {
        "chart_type": result.get("chart_type") or "bar",
        "title": result.get("title") or "Default Chart",
        "data": data,
        "labels": labels,
        "values": values,
        "summary": summary,
        "insight": summary,
    }


def build_filter_options(df: pd.DataFrame, roles) -> dict[str, list[Any]]:
    options: dict[str, list[Any]] = {}
    if roles.date_columns and not df.empty:
        date_series = df[roles.date_columns[0]].dropna()
        if not date_series.empty:
            options["year"] = sorted({int(value) for value in date_series.dt.year.unique()})
            options["month"] = sorted({int(value) for value in date_series.dt.month.unique()})
    for label, column in {
        "region": roles.region_column,
        "category": roles.category_column,
    }.items():
        if column and column in df.columns:
            options[label] = sorted(df[column].dropna().astype(str).unique().tolist())[:20]
    return options


def build_dashboard_response(df: pd.DataFrame, dataset: DatasetRecord, query_text: str = "Analyze video performance") -> dict[str, Any]:
    roles = detect_schema_roles(df)
    schema = schema_summary(df)
    default_query = query_text or "Summarize this dataset"
    chart_specs, _ = build_query_charts(df, roles, default_query)
    charts = serialize_chart_specs(chart_specs)
    return {
        "dataset": {
            "id": dataset.id,
            "name": dataset.name,
            "filename": dataset.filename,
            "rows": dataset.rows_count,
            "columns": dataset.columns_count,
        },
        "schema": schema,
        "kpis": generate_kpis(df, roles),
        "charts": charts,
        "insights": generate_insights(df, roles),
        "suggestedQuestions": suggested_questions(roles),
        "explanation": explain_dashboard(query_text, roles),
        "pipeline": [
            "User Query",
            "Intent Detection",
            "Dataset Schema Analyzer",
            "SQL Query Generator",
            "Query Validator",
            "Data Retrieval",
            "Chart Selection Engine",
            "Insight Generator",
            "Dashboard Renderer",
        ],
        "sqlPreview": generate_sql_preview(query_text, roles),
        "chart_type": charts[0]["type"] if charts else "bar",
        "title": charts[0]["title"] if charts else "Analysis",
        "labels": [item.get("label") for item in charts[0]["data"]] if charts else [],
        "values": [item.get("value") for item in charts[0]["data"]] if charts else [],
        "insight": summarize_query_result(charts, query_text),
        "table": [
            {column: serialize_value(value) for column, value in row.items()}
            for row in df.head(10).to_dict(orient="records")
        ],
        "filters": build_filter_options(df, roles),
    }


def query_result_to_dashboard(result: dict[str, Any], df: pd.DataFrame, dataset: DatasetRecord, query_text: str) -> dict[str, Any]:
    dashboard = build_dashboard_response(df, dataset, query_text)
    chart_type = result.get("chart_type", "bar")
    dashboard["charts"] = [
        {
            "id": "query-primary",
            "title": result.get("title", "Analysis"),
            "type": "bar" if chart_type == "horizontal-bar" else chart_type,
            "reason": result.get("insight", "Generated from your query."),
            "data": result.get("data")
            or [
                {"label": label, "value": value}
                for label, value in zip(result.get("labels", []), result.get("values", []))
            ],
            "config": {
                "xKey": "label",
                "yKeys": ["value"],
                "nameKey": "label",
                "valueKey": "value",
                "layout": "vertical" if chart_type == "horizontal-bar" else "horizontal",
            },
        }
    ]
    dashboard["insights"] = [result.get("insight", "Query completed successfully.")]
    dashboard["chart_type"] = chart_type
    dashboard["title"] = result.get("title", "Analysis")
    dashboard["labels"] = result.get("labels", [])
    dashboard["values"] = result.get("values", [])
    dashboard["insight"] = result.get("insight", "Query completed successfully.")
    return dashboard


def ensure_sample_dataset(db: Session) -> DatasetRecord:
    sample_path = default_video_dataset_path()
    existing = db.query(DatasetRecord).filter(DatasetRecord.file_path == str(sample_path)).first()
    if existing:
        try:
            sync_default_dataset_state(load_dataframe(existing), existing.name)
        except Exception as exc:
            logger.exception("ERROR syncing default dataset from existing record: %s", exc)
            sync_default_dataset_state()
        return existing
    if sample_path.suffix.lower() == ".json":
        df = prepare_dataframe(pd.read_json(sample_path))
    else:
        df = prepare_dataframe(pd.read_csv(sample_path))
    summary = schema_summary(df)
    preview_rows = [
        {column: serialize_value(value) for column, value in row.items()}
        for row in df.head(10).to_dict(orient="records")
    ]

    dataset = DatasetRecord(
        name="YouTube Content Creation Dataset",
        filename=sample_path.name,
        rows_count=len(df),
        columns_count=len(df.columns),
        schema_summary=summary,
        preview_rows=preview_rows,
        file_path=str(sample_path),
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    sync_default_dataset_state(df, dataset.name)
    return dataset


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/datasets")
def list_datasets(db: Session = Depends(get_db)):
    ensure_sample_dataset(db)
    datasets = db.query(DatasetRecord).order_by(DatasetRecord.created_at.desc()).all()
    return [
        {
            "id": dataset.id,
            "name": dataset.name,
            "filename": dataset.filename,
            "rows": dataset.rows_count,
            "columns": dataset.columns_count,
            "createdAt": dataset.created_at.isoformat(),
        }
        for dataset in datasets
    ]


@app.get("/dashboard/default")
def default_dashboard(db: Session = Depends(get_db)):
    try:
        dataset = ensure_sample_dataset(db)
        if not dataset:
            logger.warning("No default dataset record found for /dashboard/default")
            return fallback_dashboard_payload("No dataset loaded")

        df = load_dataframe(dataset)
        sync_default_dataset_state(df, dataset.name)
        if df is None or df.empty:
            logger.warning("Default dataset is empty in /dashboard/default")
            return fallback_dashboard_payload("Dataset is empty")

        response = build_dashboard_response(df, dataset)
        if not isinstance(response, dict):
            logger.error("Invalid dashboard response type: %s", type(response).__name__)
            return fallback_dashboard_payload("Error generating dashboard")
        return response
    except Exception as exc:
        logger.exception("ERROR in /dashboard/default: %s", exc)
        return fallback_dashboard_payload("Error generating dashboard")


@app.post("/upload")
async def upload_dataset(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename:
        return {"error": "Invalid or unsupported file"}

    suffix = Path(file.filename).suffix.lower()
    if suffix not in {".csv", ".xlsx", ".xls", ".json"}:
        return {"error": "Invalid or unsupported file"}

    content = await file.read()
    if not content:
        return {"error": "Invalid or unsupported file"}
    file.file.seek(0)

    try:
        df = parse_uploaded_dataframe(file)
    except Exception as exc:
        logger.exception("ERROR parsing upload %s: %s", file.filename, exc)
        return {"error": f"File processing failed: {str(exc)}"}

    if df is None or df.empty:
        return {"error": "Uploaded file has no data"}

    print("Uploaded file:", file.filename)
    print("Rows:", len(df))
    print("Columns:", df.columns.tolist())

    df = prepare_dataframe(df)
    summary = schema_summary(df)

    filename = f"{Path(file.filename).stem}_{len(os.listdir(DATA_DIR)) + 1}{suffix}"
    file_path = DATA_DIR / filename
    with open(file_path, "wb") as saved_file:
        saved_file.write(content)

    dataset = DatasetRecord(
        name=Path(file.filename).stem.replace("_", " ").title(),
        filename=file.filename,
        rows_count=len(df),
        columns_count=len(df.columns),
        schema_summary=summary,
        preview_rows=[
            {column: serialize_value(value) for column, value in row.items()}
            for row in df.head(10).to_dict(orient="records")
        ],
        file_path=str(file_path),
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    if "default" not in datasets or datasets["default"]["dataframe"].empty:
        sync_default_dataset_state(df, dataset.name)

    return {
        "message": "Dataset uploaded and analyzed successfully.",
        "datasetId": dataset.id,
        "datasetExplorer": {
            "datasetName": dataset.name,
            "rows": dataset.rows_count,
            "columns": dataset.columns_count,
            "columnTypes": summary["column_types"],
            "preview": dataset.preview_rows,
        },
        "schema": summary,
        "dashboard": build_dashboard_response(df, dataset),
    }


@app.get("/datasets/{dataset_id}")
def dataset_detail(dataset_id: int, db: Session = Depends(get_db)):
    dataset = db.query(DatasetRecord).filter(DatasetRecord.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return {
        "id": dataset.id,
        "name": dataset.name,
        "filename": dataset.filename,
        "rows": dataset.rows_count,
        "columns": dataset.columns_count,
        "schema": dataset.schema_summary,
        "preview": dataset.preview_rows,
    }


@app.post("/query")
def run_query(request: QueryRequest, db: Session = Depends(get_db)):
    try:
        query = (request.question or "").strip()
        filters = request.filters or {}
        dataset_id = request.datasetId

        if not query or len(query) < 3:
            return invalid_query_payload(
                "Sorry, your prompt is not valid or too short.",
                query=query,
                filters=filters,
            )

        dataset = db.query(DatasetRecord).filter(DatasetRecord.id == dataset_id).first() if dataset_id else ensure_sample_dataset(db)
        if not dataset:
            logger.warning("Dataset not found in /query. datasetId=%s", dataset_id)
            payload = fallback_query_payload("No Dataset", "Dataset not found", "Dataset not found.")
            payload["query"] = query
            payload["filters"] = filters
            return payload

        df = load_dataframe(dataset) if dataset_id else load_dataset()
        if df is None:
            logger.error("Loaded dataframe is None in /query. datasetId=%s", dataset_id)
            payload = fallback_query_payload("Error Fallback", "Something went wrong but recovered", "Loaded dataset is invalid.")
            payload["query"] = query
            payload["filters"] = filters
            return payload

        if dataset_id is None:
            sync_default_dataset_state(df, dataset.name)

        df = apply_filters(df, filters)
        if df.empty:
            logger.warning("Empty dataframe after filters in /query. datasetId=%s filters=%s", dataset_id, filters)
            payload = fallback_query_payload("Empty Dataset", "No data available")
            payload["query"] = query
            payload["filters"] = filters
            return payload

        roles = detect_schema_roles(df)
        logger.info("Query received. datasetId=%s rows=%s query=%s", dataset_id, len(df), query)

        charts, meta = build_query_charts(df, roles, query or "Analyze video performance")
        if not charts:
            logger.warning("No charts returned in /query. datasetId=%s query=%s", dataset_id, query)
            return invalid_query_payload(
                "Sorry, your prompt is not correct or data not available.",
                query=query,
                filters=filters,
            )

        if not charts[0].get("data"):
            logger.warning("Empty chart data returned in /query. datasetId=%s query=%s", dataset_id, query)
            return invalid_query_payload(
                "Sorry, your prompt is not correct or data not available.",
                query=query,
                filters=filters,
            )

        summary = summarize_query_result(charts, query or "Analyze video performance")
        payload = ensure_query_payload(
            {
                "chart_type": charts[0]["type"] if charts else "bar",
                "title": charts[0]["title"] if charts else "Default Chart",
                "data": charts[0]["data"] if charts else [],
                "summary": summary,
            }
        )

        dashboard = query_result_to_dashboard(payload, df, dataset, query or "Analyze video performance")
        dashboard["insights"] = [payload["insight"], *generate_insights(df, roles)][:4]
        dashboard["explanation"] = explain_dashboard(query or "Analyze video performance", roles)
        dashboard["sqlPreview"] = generate_sql_preview(query or "Analyze video performance", roles, filters)
        dashboard["charts"] = serialize_chart_specs(charts) or dashboard.get("charts", [])
        dashboard["title"] = payload["title"]
        dashboard["chart_type"] = payload["chart_type"]
        dashboard["labels"] = payload["labels"]
        dashboard["values"] = payload["values"]
        dashboard["insight"] = payload["insight"]
        dashboard["summary"] = payload["summary"]

        return {
            "supported": True,
            "query": query,
            "filters": filters,
            "meta": meta,
            "suggestions": suggested_questions(roles) or QUERY_SUGGESTIONS,
            **payload,
            "dashboard": dashboard,
        }
    except HTTPException as exc:
        logger.exception("ERROR in /query HTTPException: %s", exc.detail)
        return invalid_query_payload(
            "Sorry, your prompt is not valid or cannot be understood. Please try another query.",
            query=(request.question or "").strip(),
            filters=request.filters or {},
        )
    except Exception as exc:
        logger.exception("ERROR in /query: %s", exc)
        return invalid_query_payload(
            "Sorry, your prompt is not valid or cannot be understood. Please try another query.",
            query=(request.question or "").strip(),
            filters=request.filters or {},
        )


@app.get("/drilldown")
def drilldown(
    dataset_id: int = Query(...),
    chart_id: str = Query(...),
    label: str = Query(...),
    db: Session = Depends(get_db),
):
    try:
        label = str(label)
        print("Label:", label)
        print("Chart ID:", chart_id)

        if label.lower() in {"true", "false", "none", "null"}:
            return {"title": "Invalid Selection", "items": []}

        dataset = db.query(DatasetRecord).filter(DatasetRecord.id == dataset_id).first()
        if not dataset:
            return {"title": "Error", "items": []}

        df = load_dataframe(dataset)
        roles = detect_schema_roles(df)
        return drilldown_details(df, roles, chart_id, label)
    except Exception as exc:
        print("Drilldown error:", str(exc))
        return {"title": "Error", "items": []}
