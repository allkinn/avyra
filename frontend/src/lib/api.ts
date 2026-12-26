import type {
  AcademicProfileSummary,
  ApiHealth,
  DiscoveryState,
  ResearchProject,
  SupervisorReview,
} from "../types";
const localHostname = typeof window !== "undefined" && ["localhost", "127.0.0.1"].includes(window.location.hostname) ? window.location.hostname : null;
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || (localHostname ? `http://${localHostname}:8000/api/v1` : "/api/v1");
export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(API_BASE_URL + path, {
      ...init,
      credentials: "include",
      headers: {
        Accept: "application/json",
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...init?.headers,
      },
    });
  } catch {
    throw new Error("Backend belum terhubung. Jalankan Avyra melalui dev.sh atau dev.ps1.");
  }
  if (!response.ok) {
    if (response.status === 401 && import.meta.env.VITE_AVYRA_MULTIUSER === "true") window.dispatchEvent(new Event("avyra-session-expired"));
    let message = "Permintaan ke Avyra API gagal.";
    try {
      const data = await response.json();
      if (typeof data.detail === "string") message = data.detail;
    } catch {
      /* safe fallback */
    }
    throw Object.assign(new Error(message), { status: response.status });
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
const path = (id: string) => "/projects/" + encodeURIComponent(id);
export const api = {
  health: () => request<ApiHealth>("/health"),
  profiles: () => request<AcademicProfileSummary[]>("/academic-profiles"),
  async projects() {
    const rows: ResearchProject[] = [];
    for (;;) {
      const batch = await request<ResearchProject[]>("/projects?limit=100&offset=" + rows.length);
      rows.push(...batch);
      if (batch.length < 100) return rows;
    }
  },
  renameProject: (id: string, title: string) =>
    request<ResearchProject>(path(id), { method: "PATCH", body: JSON.stringify({ title }) }),
  deleteProject: (id: string) => request<void>(path(id), { method: "DELETE" }),
  revisit: (id: string, field: string) =>
    request<DiscoveryState>(path(id) + "/discovery/revisit/" + encodeURIComponent(field), { method: "POST" }),
  project: (id: string) => request<ResearchProject>(path(id)),
  createProject: (profileId: string, title: string) =>
    request<ResearchProject>("/projects", {
      method: "POST",
      body: JSON.stringify({ title, academic_profile_id: profileId, student_context: {} }),
    }),
  discovery: (id: string) => request<DiscoveryState>(path(id) + "/discovery"),
  sendDiscoveryMessage: (
    id: string,
    content: string,
    expected_field: string | null,
    use_ai: boolean,
    confirm_cloud_data_transfer = false,
  ) =>
    request<DiscoveryState>(path(id) + "/discovery/messages", {
      method: "POST",
      body: JSON.stringify({ content, expected_field, use_ai, confirm_cloud_data_transfer }),
    }),
  submitTopic: (id: string, topicBrief: string) =>
    request<{ project_id: string; current_stage: string; topic_brief: string }>(
      path(id) + "/submit-to-supervisor",
      { method: "POST", body: JSON.stringify({ topic_brief: topicBrief }) },
    ),
  reopenTopic: (id: string) => request<{project_id:string;current_stage:string}>(path(id)+"/reopen-topic", {method:"POST"}),
  supervisorReviews: (id: string) => request<SupervisorReview[]>(path(id) + "/supervisor-reviews"),
  recordSupervisorReview: (id: string, feedbackText: string, decision: "changes_requested" | "approved") =>
    request<SupervisorReview>(path(id) + "/supervisor-reviews", {
      method: "POST",
      body: JSON.stringify({ feedback_text: feedbackText, decision }),
    }),
  resubmitAfterRevision: (id: string, reviewId: string, summary: string) =>
    request<SupervisorReview & { current_stage: string }>(
      path(id) + "/supervisor-reviews/" + encodeURIComponent(reviewId) + "/resubmit",
      { method: "POST", body: JSON.stringify({ revision_summary: summary }) },
    ),
  startProposal: (id: string) =>
    request<{ project_id: string; current_stage: string }>(path(id) + "/start-proposal", { method: "POST" }),
};
