from __future__ import annotations

import io
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd
from pydantic import BaseModel
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from ai_engine import explain_dashboard, generate_insights
from database import Base, engine, get_db
from models import DatasetRecord
from query_engine import (
    add_video_metrics,
    apply_filters,
    build_query_charts,
    detect_schema_roles,
    drilldown_details,
    generate_kpis,
    generate_sql_preview,
    is_video_dataset,
    parse_dates,
    schema_summary,
    summarize_query_result,
    suggested_questions,
    to_chart_spec,
    likes_by_category,
    sentiment_by_category,
    top_videos_by_engagement,
    top_videos_by_views,
    views_by_category,
    views_by_region,
    views_over_time,
    engagement_by_category,
)


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

app = FastAPI(title="InsightFlow API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)


class QueryRequest(BaseModel):
    question: str = ""
    datasetId: int | None = None
    filters: dict[str, Any] = {}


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
    return add_video_metrics(parse_dates(frame))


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
    return add_video_metrics(parse_dates(df))


def load_dataset() -> pd.DataFrame:
    path = default_video_dataset_path()
    if not path.exists():
        raise HTTPException(status_code=500, detail="Video dataset not found.")
    if path.suffix.lower() == ".json":
        df = pd.read_json(path)
    else:
        df = pd.read_csv(path)
    return add_video_metrics(parse_dates(df))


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


def build_filter_options(df: pd.DataFrame, roles) -> dict[str, list[Any]]:
    options: dict[str, list[Any]] = {}
    if roles.date_columns and not df.empty:
        date_series = df[roles.date_columns[0]].dropna()
        if not date_series.empty:
            options["year"] = sorted({int(value) for value in date_series.dt.year.unique()})
            options["month"] = sorted({int(value) for value in date_series.dt.month.unique()})
    for label, column in {
        "region": roles.region_column,
        "product_category": roles.category_column,
        "campaign_type": roles.campaign_column,
        "language": "language" if "language" in df.columns else None,
    }.items():
        if column and column in df.columns:
            options[label] = sorted(df[column].dropna().astype(str).unique().tolist())[:20]
    return options


def build_dashboard_response(df: pd.DataFrame, dataset: DatasetRecord, query_text: str = "Analyze my business data") -> dict[str, Any]:
    roles = detect_schema_roles(df)
    schema = schema_summary(df)
    if is_video_dataset(df):
        charts = [
            to_chart_spec(views_over_time(df), "default-1"),
            to_chart_spec(views_by_category(df), "default-2"),
            to_chart_spec(views_by_region(df), "default-3"),
            to_chart_spec(engagement_by_category(df), "default-4"),
            to_chart_spec(likes_by_category(df), "default-5"),
            to_chart_spec(top_videos_by_engagement(df), "default-6"),
        ]
    else:
        charts = []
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
            "data": [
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


def resolve_video_query(df: pd.DataFrame, question: str) -> dict[str, Any]:
    q = question.lower().strip()
    if not q:
        return views_by_category(df)
    if "engagement" in q and "video" in q:
        return top_videos_by_engagement(df)
    if "engagement" in q:
        return engagement_by_category(df)
    if "sentiment" in q:
        return sentiment_by_category(df)
    if "likes" in q and "category" in q:
        return likes_by_category(df)
    if "region" in q:
        return views_by_region(df)
    if ("video" in q and ("most views" in q or "top" in q or "highest" in q)) or "top videos" in q:
        return top_videos_by_views(df)
    if "time" in q or "trend" in q or "monthly" in q:
        return views_over_time(df)
    if "category" in q and "views" in q:
        return views_by_category(df)
    return views_by_category(df)


def ensure_sample_dataset(db: Session) -> DatasetRecord:
    sample_path = default_video_dataset_path()
    existing = db.query(DatasetRecord).order_by(DatasetRecord.created_at.desc()).first()
    if existing and Path(existing.file_path) == sample_path:
        return existing
    if sample_path.suffix.lower() == ".json":
        df = add_video_metrics(parse_dates(pd.read_json(sample_path)))
    else:
        df = add_video_metrics(parse_dates(pd.read_csv(sample_path)))
    summary = schema_summary(df)
    preview_rows = [
        {column: serialize_value(value) for column, value in row.items()}
        for row in df.head(10).to_dict(orient="records")
    ]

    if existing:
        existing.name = "YouTube Content Creation Dataset"
        existing.filename = sample_path.name
        existing.rows_count = len(df)
        existing.columns_count = len(df.columns)
        existing.schema_summary = summary
        existing.preview_rows = preview_rows
        existing.file_path = str(sample_path)
        db.commit()
        db.refresh(existing)
        return existing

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
    dataset = ensure_sample_dataset(db)
    df = load_dataframe(dataset)
    return build_dashboard_response(df, dataset)


@app.post("/upload")
async def upload_dataset(file: UploadFile = File(...), db: Session = Depends(get_db)):
    suffix = Path(file.filename).suffix.lower()
    if suffix not in {".csv", ".xlsx", ".xls", ".json"}:
        raise HTTPException(status_code=400, detail="Only CSV, Excel, and JSON files are supported.")

    content = await file.read()
    try:
        if suffix == ".json":
            df = pd.read_json(io.BytesIO(content))
        elif suffix in {".xlsx", ".xls"}:
            df = pd.read_excel(io.BytesIO(content))
        else:
            df = pd.read_csv(io.BytesIO(content))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse file: {exc}") from exc

    df = add_video_metrics(parse_dates(df))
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
    dataset_id = request.datasetId
    query = request.question.strip()
    filters = request.filters or {}

    dataset = db.query(DatasetRecord).filter(DatasetRecord.id == dataset_id).first() if dataset_id else ensure_sample_dataset(db)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    df = load_dataframe(dataset) if dataset_id else load_dataset()
    df = apply_filters(df, filters)
    if not query:
        default_result = views_by_category(df)
        return {
            "supported": True,
            "query": "",
            "intent": {"intent": "default_dashboard", "filters": filters},
            "filters": filters,
            "chart_type": default_result["chart_type"],
            "title": default_result["title"],
            "labels": default_result["labels"],
            "values": default_result["values"],
            "insight": default_result["insight"],
            "dashboard": build_dashboard_response(df, dataset, "Analyze video performance"),
        }

    if df.empty:
        return {"error": "No rows match the current filters.", "supported": False}

    result = resolve_video_query(df, query)
    roles = detect_schema_roles(df)
    dashboard = query_result_to_dashboard(result, df, dataset, query)
    dashboard["insights"] = [result["insight"], *generate_insights(df, roles)][:4]
    dashboard["explanation"] = explain_dashboard(query, roles)
    dashboard["sqlPreview"] = generate_sql_preview(query, roles, filters)

    return {
        "supported": True,
        "query": query,
        "filters": filters,
        "chart_type": result["chart_type"],
        "title": result["title"],
        "labels": result["labels"],
        "values": result["values"],
        "insight": result["insight"],
        "dashboard": dashboard,
    }


@app.get("/drilldown")
def drilldown(
    dataset_id: int = Query(...),
    chart_id: str = Query(...),
    label: str = Query(...),
    db: Session = Depends(get_db),
):
    dataset = db.query(DatasetRecord).filter(DatasetRecord.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    df = load_dataframe(dataset)
    roles = detect_schema_roles(df)
    return drilldown_details(df, roles, chart_id, label)
