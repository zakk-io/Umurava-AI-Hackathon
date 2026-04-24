import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:7000";

const api = axios.create({
  baseURL: API_BASE_URL,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("umurava_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const authApi = {
  register(payload) {
    return api.post("/api/auth/register", payload);
  },
  login(payload) {
    return api.post("/api/auth/login", payload);
  },
  profile() {
    return api.get("/api/auth/profile?page=1&limit=5");
  },
};

export const jobsApi = {
  list({ status = "", page = 1, limit = 20 } = {}) {
    const params = new URLSearchParams();
    if (page)   params.append("page",   page);
    if (limit)  params.append("limit",  limit);
    if (status) params.append("status", status);
    return api.get(`/api/jobs?${params.toString()}`);
  },
  get(jobId) {
    return api.get(`/api/jobs/${jobId}`);
  },
  create(payload) {
    return api.post("/api/jobs", payload);
  },
  update(jobId, payload) {
    return api.put(`/api/jobs/${jobId}`, payload);
  },
  delete(jobId) {
    return api.delete(`/api/jobs/${jobId}`);
  },
  screen(jobId, topN = 10) {
    return api.post(`/api/jobs/${jobId}/screen`, { topN });
  },
  shortlists(jobId) {
    return api.get(`/api/jobs/${jobId}/shortlists`);
  },
};

export const docsApi = {
  list({ jobId = "", page = 1, limit = 20, q = "" } = {}) {
    const params = new URLSearchParams({ page, limit });
    if (jobId) params.append("jobId", jobId);
    if (q)     params.append("q",     q);
    return api.get(`/api/docs?${params.toString()}`);
  },
  getDoc(docId) {
    // Returns doc with populated talentProfile + analysis
    return api.get(`/api/docs/${docId}`);
  },
  upload(formData) {
    return api.post("/api/docs/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
  },
  bulkUpload(formData) {
    return api.post("/api/docs/upload/bulk", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
  },
  analyzeOne(docId) {
    return api.post(`/api/docs/${docId}/analyze`);
  },
  bulkAnalyze({ jobId, topN = 10 }) {
    return api.post("/api/docs/analyze/bulk", { jobId, topN });
  },
  remove(docId) {
    return api.delete(`/api/docs/${docId}`);
  },
  download(docId) {
    return api.get(`/api/docs/${docId}/download`, { responseType: "blob" });
  },
  getShortlist(shortlistId) {
    return api.get(`/api/docs/shortlists/${shortlistId}`);
  },
};

export default api;
