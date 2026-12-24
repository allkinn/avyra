export type AIProvider = "openai" | "anthropic" | "gemini" | "deepseek" | "ollama" | "chatgpt";
export type CredentialSource = "managed" | "byok" | "local" | "chatgpt";

export interface AIProviderInfo {
  provider: AIProvider;
  display_name: string;
  supports_byok: boolean;
  managed_available: boolean;
  supports_local: boolean;
  default_base_url: string;
}

export interface AIConnection {
  id: string;
  owner_id: string;
  provider: AIProvider;
  connection_type: CredentialSource;
  label: string;
  base_url: string | null;
  connection_status: "pending" | "connected" | "error" | string;
  last_tested_at: string | null;
  last_test_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface AIModel {
  connection_id?: string;
  provider: AIProvider;
  model_id: string;
  display_name: string;
  capabilities: Record<string, unknown>;
  context_window: number | null;
  max_output_tokens: number | null;
  availability_status: string;
}

export interface AIPreferences {
  owner_id: string;
  mode: "simple" | "advanced";
  performance_mode: "auto" | "fast" | "balanced" | "quality" | "local";
  default_connection_id: string | null;
  default_model_id: string | null;
  cloud_allowed: boolean;
  ask_before_cloud: boolean;
  local_preferred: boolean;
  daily_budget_limit: number | null;
  monthly_budget_limit: number | null;
  updated_at: string;
}

export interface AIAssignment {
  id: string;
  owner_id: string;
  agent_key: string;
  selection_strategy: "inherit" | "pinned";
  provider_connection_id: string | null;
  model_id: string | null;
  quality_profile: "fast" | "balanced" | "quality";
  updated_at: string;
}

export interface AIUsageEvent {
  id: string;
  agent_key: string;
  provider: string;
  model_id: string;
  credential_source: string;
  input_tokens: number | null;
  output_tokens: number | null;
  latency_ms: number;
  estimated_cost: number | null;
  created_at: string;
}

export interface AIUsageSummary {
  period_days: number;
  request_count: number;
  input_tokens: number;
  output_tokens: number;
  estimated_cost: number | null;
  events: AIUsageEvent[];
}
