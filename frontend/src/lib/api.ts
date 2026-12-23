import type { AcademicProfileSummary, ApiHealth, ResearchProject } from "../types";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(API_BASE_URL + path, {
      ...init,
      headers: {
        Accept: "application/json",
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...init?.headers,
      },
    });
  } catch {
    throw new Error("Backend belum terhubung. Jalankan AVYRA melalui dev.sh atau dev.ps1.");
  }

  if (!response.ok) {
    let message = "Permintaan ke AVYRA API gagal.";
    try {
      const payload = await response.json();
      if (typeof payload.detail === "string") message = payload.detail;
    } catch {
      // Use the safe fallback message for non-JSON errors.
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<ApiHealth>("/health"),
  profiles: () => request<AcademicProfileSummary[]>("/academic-profiles"),
  projects: () => request<ResearchProject[]>("/projects"),
  createProject: (title: string, academicProfileId: string) =>
    request<ResearchProject>("/projects", {
      method: "POST",
      body: JSON.stringify({
        title: title.trim() || "Riset Baru",
        academic_profile_id: academicProfileId,
        student_context: {},
      }),
    }),
};
