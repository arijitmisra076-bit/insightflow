# InsightFlow

InsightFlow is a hackathon-ready AI-powered conversational business intelligence platform built with React, TailwindCSS, Recharts, FastAPI, Pandas, and Gemini.

## Features

- Conversational BI dashboard with AI prompt bar and smart suggestions
- Automatic KPI cards, interactive charts, drill-down analytics, and AI explanations
- CSV and Excel upload with schema detection and dataset explorer
- Voice query support using the browser speech recognition API
- Dynamic filters for year, month, region, product category, and campaign type
- AI safety guardrails that reject unsupported questions
- Gemini-ready intent parsing with a safe rule-based fallback for local demos

## Run Locally

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Optional environment variables:

```bash
set GEMINI_API_KEY=your_key
set GEMINI_MODEL=gemini-1.5-flash
set DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/insightflow
```

You can also place these in `backend/.env`. That file is loaded automatically by the backend at startup.

If `DATABASE_URL` is not set, the backend uses local SQLite for a zero-setup demo.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Optional frontend environment variable:

```bash
set VITE_API_BASE_URL=http://127.0.0.1:8000
```

For local demo stability, use one of these matching frontend origins:

```bash
http://localhost:5173
http://127.0.0.1:5173
```
