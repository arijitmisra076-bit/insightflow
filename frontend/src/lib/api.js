import axios from "axios";

const baseURL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

const api = axios.create({
  baseURL
});

export const fetchDefaultDashboard = async () => (await api.get("/dashboard/default")).data;
export const fetchDatasets = async () => (await api.get("/datasets")).data;
export const fetchDatasetDetail = async (datasetId) => (await api.get(`/datasets/${datasetId}`)).data;
export const runInsightQuery = async (payload) => {
  const response = await fetch(`${baseURL}/query`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      question: payload.question || payload.query || "",
      datasetId: payload.datasetId,
      filters: payload.filters || {}
    })
  });

  if (!response.ok) {
    throw new Error(`Query failed with status ${response.status}`);
  }

  return response.json();
};
export const uploadDataset = async (file) => {
  const formData = new FormData();
  formData.append("file", file);
  return (await api.post("/upload", formData, { headers: { "Content-Type": "multipart/form-data" } })).data;
};
export const fetchDrilldown = async (params) => (await api.get("/drilldown", { params })).data;

export default api;
