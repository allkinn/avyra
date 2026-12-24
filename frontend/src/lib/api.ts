import type { AcademicProfileSummary, ApiHealth, DiscoveryState, ResearchProject, SupervisorReview } from "../types";
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1";
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(API_BASE_URL + path, { ...init, headers: { Accept: "application/json", ...(init?.body ? { "Content-Type": "application/json" } : {}), ...init?.headers } });
  } catch { throw new Error("Backend belum terhubung. Jalankan AVYRA melalui dev.sh atau dev.ps1."); }
  if (!response.ok) {
    let message = "Permintaan ke AVYRA API gagal.";
    try { const data = await response.json(); if (typeof data.detail === "string") message = data.detail; } catch { /* safe fallback */ }
    throw new Error(message);
  }
  return (await response.json()) as T;
}
const path = (id: string) => "/projects/" + encodeURIComponent(id);
export const api = {
  health: () => request<ApiHealth>("/health"),
  profiles: () => request<AcademicProfileSummary[]>("/academic-profiles"),
  projects: () => request<ResearchProject[]>("/projects"),
  project: (id: string) => request<ResearchProject>(path(id)),
  createProject: (profileId: string) => request<ResearchProject>("/projects", { method: "POST", body: JSON.stringify({ title: "Riset Baru", academic_profile_id: profileId, student_context: {} }) }),
  discovery: (id: string) => request<DiscoveryState>(path(id) + "/discovery"),
  sendDiscoveryMessage: (id: string, content: string) => request<DiscoveryState>(path(id) + "/discovery/messages", { method: "POST", body: JSON.stringify({ content }) }),
  submitTopic: (id: string, topicBrief: string) => request<{ project_id: string; current_stage: string; topic_brief: string }>(path(id) + "/submit-to-supervisor", { method: "POST", body: JSON.stringify({ topic_brief: topicBrief }) }),
  supervisorReviews: (id: string) => request<SupervisorReview[]>(path(id) + "/supervisor-reviews"),
  recordSupervisorReview: (id: string, feedbackText: string, decision: "changes_requested" | "approved") => request<SupervisorReview>(path(id) + "/supervisor-reviews", { method: "POST", body: JSON.stringify({ feedback_text: feedbackText, decision }) }),
  resubmitAfterRevision: (id: string, reviewId: string, summary: string) => request<SupervisorReview & { current_stage: string }>(path(id) + "/supervisor-reviews/" + encodeURIComponent(reviewId) + "/resubmit", { method: "POST", body: JSON.stringify({ revision_summary: summary }) }),
  startProposal: (id: string) => request<{ project_id: string; current_stage: string }>(path(id) + "/start-proposal", { method: "POST" }),
};
