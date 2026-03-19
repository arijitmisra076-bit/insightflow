import { useEffect, useRef, useState } from "react";
import toast from "react-hot-toast";
import ChartCard from "./charts/ChartCard";
import Header from "./components/Header";
import KpiCard from "./components/KpiCard";
//import Sidebar from "./components/Sidebar";
import FiltersBar from "./dashboard/FiltersBar";
import InsightsPanel from "./dashboard/InsightsPanel";
import { exportDashboard } from "./lib/export";
import { fetchDatasetDetail, fetchDatasets, fetchDefaultDashboard, fetchDrilldown, runInsightQuery, uploadDataset } from "./lib/api";
import DataTable from "./reports/DataTable";
import UploadPanel from "./upload/UploadPanel";

const defaultPrompt = "Which category has the most views";
const exportOptions = ["PDF Report", "CSV", "Excel", "PNG Image"];

function buildChartFromFlatResponse(result) {
  if (result?.chart_type === "none") {
    return [];
  }
  if (!result?.labels?.length || !result?.values?.length) {
    return [];
  }
  return [
    {
      id: "query-primary",
      title: result.title || "Analysis",
      type: result.chart_type === "horizontal-bar" ? "bar" : result.chart_type || "bar",
      reason: result.insight || "Generated from your query.",
      data: result.labels.map((label, index) => ({
        label,
        value: result.values[index]
      })),
      config: {
        xKey: "label",
        yKeys: ["value"],
        nameKey: "label",
        valueKey: "value",
        layout: result.chart_type === "horizontal-bar" ? "vertical" : "horizontal"
      }
    }
  ];
}

function normalizeDashboardResponse(result, previousDashboard) {
  if (result?.chart_type === "none") {
    return {
      ...(previousDashboard || {}),
      charts: [],
      insights: [result.summary || "Sorry, your prompt is not correct. Try another query."],
      suggestedQuestions: result.suggestions || previousDashboard?.suggestedQuestions || [],
      title: result.title || "Invalid Query",
      chart_type: "none",
      labels: [],
      values: []
    };
  }
  if (result?.dashboard) {
    return result.dashboard;
  }
  return {
    ...(previousDashboard || {}),
    charts: buildChartFromFlatResponse(result),
    insights: result?.insight ? [result.insight] : previousDashboard?.insights || [],
    title: result?.title || previousDashboard?.title || "Analysis",
    chart_type: result?.chart_type || previousDashboard?.chart_type || "bar",
    labels: result?.labels || previousDashboard?.labels || [],
    values: result?.values || previousDashboard?.values || []
  };
}

export default function App() {
  const dashboardRef = useRef(null);
  const [dashboard, setDashboard] = useState(null);
  const [query, setQuery] = useState(defaultPrompt);
  const [filters, setFilters] = useState({});
  const [drilldown, setDrilldown] = useState(null);
  const [datasetExplorer, setDatasetExplorer] = useState(null);
  const [datasets, setDatasets] = useState([]);
  const [activeDatasetId, setActiveDatasetId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const invalidPrompt = dashboard?.chart_type === "none";

  useEffect(() => {
    const loadDefault = async () => {
      try {
        setLoading(true);
        const [dashboardData, datasetsData] = await Promise.all([fetchDefaultDashboard(), fetchDatasets()]);
        setDashboard(dashboardData);
        setDatasetExplorer({
          datasetName: dashboardData.dataset.name,
          rows: dashboardData.dataset.rows,
          columns: dashboardData.dataset.columns,
          columnTypes: dashboardData.schema.column_types,
          preview: dashboardData.table
        });
        setActiveDatasetId(dashboardData.dataset.id);
        setDatasets(datasetsData);
      } catch (error) {
        const message = error?.response?.data?.detail || error?.message || "Failed to load InsightFlow dashboard.";
        toast.error(message);
      } finally {
        setLoading(false);
      }
    };

    loadDefault();
  }, []);

  const handleGenerateDashboard = async (incomingQuery = query, incomingFilters = filters, datasetIdOverride = activeDatasetId) => {
    try {
      setLoading(true);
      const result = await runInsightQuery({
        datasetId: datasetIdOverride,
        query: incomingQuery,
        filters: incomingFilters
      });
      if (result.chart_type === "none") {
        setDashboard((currentDashboard) => normalizeDashboardResponse(result, currentDashboard));
        return;
      }
      if (result.error) {
        toast.error(result.error);
        return;
      }
      setDashboard((currentDashboard) => normalizeDashboardResponse(result, currentDashboard));
    } catch (error) {
      toast.error(error?.message || "Failed to run AI query.");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    await handleGenerateDashboard();
  };

  const handleSuggestionClick = async (value) => {
    setQuery(value);
    await handleGenerateDashboard(value, filters);
  };

  const handleFilterChange = async (key, value) => {
    const nextFilters = { ...filters, [key]: value };
    setFilters(nextFilters);
    await handleGenerateDashboard(query, nextFilters);
  };

  const handleUpload = async (file) => {
    try {
      setUploading(true);
      const result = await uploadDataset(file);
      setDashboard(result.dashboard);
      setDatasetExplorer(result.datasetExplorer);
      setActiveDatasetId(result.datasetId);
      setFilters({});
      setDrilldown(null);
      toast.success("Dataset uploaded and analyzed.");
      setDatasets(await fetchDatasets());
    } catch (error) {
      const message = error?.response?.data?.detail || error?.message || "Dataset upload failed.";
      toast.error(message);
    } finally {
      setUploading(false);
    }
  };

  const handleDatasetSelect = async (datasetId) => {
    try {
      setLoading(true);
      const detail = await fetchDatasetDetail(datasetId);
      setActiveDatasetId(datasetId);
      setDatasetExplorer({
        datasetName: detail.name,
        rows: detail.rows,
        columns: detail.columns,
        columnTypes: detail.schema.column_types,
        preview: detail.preview
      });
      setFilters({});
      setDrilldown(null);
      const result = await runInsightQuery({ datasetId, query: "Analyze my business data", filters: {} });
      if (!result.error) {
        setDashboard((currentDashboard) => normalizeDashboardResponse(result, currentDashboard));
      }
    } catch (error) {
      const message = error?.response?.data?.detail || error?.message || "Failed to switch datasets.";
      toast.error(message);
    } finally {
      setLoading(false);
    }
  };

  const handleDrilldown = async (chartId, label) => {
    if (!label || !activeDatasetId) return;
    try {
      setDrilldown(await fetchDrilldown({ dataset_id: activeDatasetId, chart_id: chartId, label }));
    } catch (error) {
      const message = error?.response?.data?.detail || error?.message || "Unable to load drill-down insights.";
      toast.error(message);
    }
  };

  const handleExport = async (format) => {
    try {
      await exportDashboard(format, dashboard?.table || [], dashboardRef.current);
      toast.success(`${format} export started.`);
    } catch (error) {
      toast.error(`Failed to export ${format}.`);
    }
  };

  return (
    <div className="min-h-screen bg-page px-4 py-6 text-white md:px-6 xl:px-8">
      <div className="mx-auto flex max-w-[1680px]">
        {/* <div className="mx-auto flex max-w-[1680px] gap-6"> */}
        {/* <Sidebar /> */}
        <main ref={dashboardRef} className="flex-1 space-y-6">
          <Header
            query={query}
            setQuery={setQuery}
            onSubmit={handleSubmit}
            suggestions={dashboard?.suggestedQuestions || []}
            onSuggestionClick={handleSuggestionClick}
          />

          <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_340px]">
            <section className="space-y-6">
              <FiltersBar filters={filters} options={dashboard?.filters} onChange={handleFilterChange} />
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {(dashboard?.kpis || []).map((item) => (
                  <KpiCard key={item.title} item={item} />
                ))}
              </div>
              <div className="grid gap-6 xl:grid-cols-2">
                {(dashboard?.charts || []).map((chart) => (
                  <ChartCard key={chart.id} chart={chart} onDrilldown={handleDrilldown} />
                ))}
              </div>
              {invalidPrompt && (
                <div className="glass rounded-[28px] p-6">
                  <h3 className="text-lg font-semibold text-white">Query Help</h3>
                  <p className="mt-2 text-sm text-slate-300">
                    Sorry, your prompt is not correct. Try something like:
                  </p>
                  <div className="mt-4 space-y-2 text-sm text-slate-200">
                    {(dashboard?.suggestedQuestions?.length ? dashboard.suggestedQuestions : [
                      "Show views by category",
                      "Show top videos",
                      "Show engagement by region"
                    ]).map((item) => (
                      <p key={item}>• {item}</p>
                    ))}
                  </div>
                </div>
              )}
              <DataTable rows={dashboard?.table || []} />
            </section>

            <section className="space-y-6">
              <InsightsPanel
                insights={dashboard?.insights}
                explanation={dashboard?.explanation}
                drilldown={drilldown}
                pipeline={dashboard?.pipeline}
                sqlPreview={dashboard?.sqlPreview}
              />
              <UploadPanel onUpload={handleUpload} datasetExplorer={datasetExplorer} loading={uploading} />
              <div className="glass rounded-[28px] p-5">
                <h3 className="text-lg font-semibold text-white">Available Datasets</h3>
                <div className="mt-4 space-y-3">
                  {datasets.map((dataset) => (
                    <button
                      key={dataset.id}
                      onClick={() => handleDatasetSelect(dataset.id)}
                      className={`w-full rounded-2xl border p-4 text-left text-sm transition ${dataset.id === activeDatasetId ? "border-blue-400/50 bg-blue-500/10" : "border-slate-700 bg-slate-900/60 hover:border-blue-400/40 hover:shadow-glow"}`}
                    >
                      <p className="font-medium text-white">{dataset.name}</p>
                      <p className="mt-1 text-slate-400">{dataset.rows} rows | {dataset.columns} columns</p>
                    </button>
                  ))}
                </div>
              </div>
              <div className="glass rounded-[28px] p-5">
                <h3 className="text-lg font-semibold text-white">Export Options</h3>
                <div className="mt-4 grid grid-cols-2 gap-3">
                  {exportOptions.map((item) => (
                    <button
                      key={item}
                      onClick={() => handleExport(item)}
                      className="rounded-2xl border border-slate-700 bg-slate-900/60 px-4 py-3 text-sm text-slate-200 transition hover:border-blue-400/40 hover:text-white hover:shadow-glow"
                    >
                      {item}
                    </button>
                  ))}
                </div>
              </div>
            </section>
          </div>

          {loading && (
            <div className="glass fixed bottom-6 right-6 rounded-2xl px-4 py-3 text-sm text-slate-200 shadow-glow">
              Generating insights...
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
