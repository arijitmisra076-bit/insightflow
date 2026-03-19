import axios from "axios";

const baseURL = import.meta.env.VITE_API_BASE_URL || "";

const api = axios.create({
  baseURL
});

export const fetchDefaultDashboard = async () => (await api.get("/dashboard/default")).data;
export const fetchDatasets = async () => (await api.get("/datasets")).data;
export const fetchDatasetDetail = async (datasetId) => (await api.get(`/datasets/${datasetId}`)).data;
export const runInsightQuery = async (payload) => (
  await api.post("/query", {
    question: payload.question || payload.query || "",
    datasetId: payload.datasetId,
    filters: payload.filters || {}
  })
).data;
export const uploadDataset = async (file) => {
  const formData = new FormData();
  formData.append("file", file);
  return (await api.post("/upload", formData)).data;
};
export const fetchDrilldown = async (params) => (await api.get("/drilldown", { params })).data;

export default api;
