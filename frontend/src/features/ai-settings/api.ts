import type {
  AIConnection,
  AIAssignment,
  AIModel,
  AIProviderInfo,
  AIPreferences,
  AIUsageSummary,
} from "./types";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1";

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
    let message = "Permintaan AI Gateway gagal.";
    try {
      const body = await response.json();
      if (typeof body.detail === "string") message = body.detail;
    } catch {
      // Keep a safe fallback when the backend does not return JSON.
    }
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export interface ConnectionTestResult {
  connection: AIConnection;
  models: AIModel[];
}

export const aiSettingsApi = {
  providers: () => request<AIProviderInfo[]>("/ai/providers"),
  connections: () => request<AIConnection[]>("/ai/connections"),
  createConnection: (payload: {
    provider: string;
    connection_type: "managed" | "byok" | "local";
    label?: string;
    api_key?: string;
    base_url?: string;
  }) => request<AIConnection>("/ai/connections", {
    method: "POST",
    body: JSON.stringify(payload),
  }),
  testConnection: (id: string) => request<ConnectionTestResult>("/ai/connections/" + encodeURIComponent(id) + "/test", {
    method: "POST",
  }),
  deleteConnection: (id: string) => request<void>("/ai/connections/" + encodeURIComponent(id), {
    method: "DELETE",
  }),
  models: () => request<AIModel[]>("/ai/models"),
  preferences: () => request<AIPreferences>("/ai/preferences"),
  updatePreferences: (payload: Partial<AIPreferences>) => request<AIPreferences>("/ai/preferences", {
    method: "PATCH",
    body: JSON.stringify(payload),
  }),
  assignments: () => request<AIAssignment[]>("/ai/assignments"),
  updateAssignment: (agentKey: string, payload: {
    selection_strategy: "inherit" | "pinned";
    provider_connection_id?: string | null;
    model_id?: string | null;
    quality_profile?: "fast" | "balanced" | "quality";
  }) => request<AIAssignment>("/ai/assignments/" + encodeURIComponent(agentKey), {
    method: "PUT",
    body: JSON.stringify(payload),
  }),
  usage: () => request<AIUsageSummary>("/ai/usage"),
  ollamaStatus: () => request<{ available: boolean; base_url: string; version: string | null }>("/ai/ollama/status"),
};
