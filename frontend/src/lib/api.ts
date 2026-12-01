export interface HealthResponse {
  status: string;
  app_name: string;
  database_connected: boolean;
  database_dialect: string;
  model_provider: string;
  timestamp: string;
}

export interface ModuleStatusItem {
  key: string;
  name: string;
  phase: number;
  status: "implemented" | "planned" | string;
  description: string;
}

export interface SystemStatusResponse {
  app_name: string;
  phase_completed: number;
  database_dialect: string;
  table_count: number;
  table_names: string[];
  record_counts: Record<string, number>;
  synthetic_dataset_ready: boolean;
  modules: ModuleStatusItem[];
}

export interface TravellerProfile {
  id: string;
  email: string;
  full_name: string;
  home_city: string | null;
  preferred_currency: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  explicit_preference_count: number;
  inferred_preference_count: number;
}

export type PreferenceCategory =
  | "interest"
  | "budget"
  | "transport"
  | "dietary"
  | "pace"
  | "accommodation";

export type PreferenceSourceType = "explicit" | "inferred";

export interface TravellerPreference {
  id: string;
  user_id: string;
  category: PreferenceCategory | string;
  key: string;
  value_json: Record<string, unknown>;
  source_type: PreferenceSourceType;
  confidence: number;
  evidence_text: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AgentEvidenceItem {
  source: string;
  detail: string;
  is_synthetic: boolean;
}

export interface AgentResponse {
  agent_name: string;
  status: "success" | "partial" | "needs_input" | "awaiting_approval" | "error";
  result: Record<string, unknown>;
  evidence: AgentEvidenceItem[];
  warnings: string[];
  confidence: number | null;
  requires_approval: boolean;
  next_action: string | null;
}

export interface OnboardingPayload {
  email: string;
  full_name: string;
  home_city?: string;
  preferred_currency: string;
  interests: string[];
  budget_limit_inr: number;
  transport_mode: string;
  travel_pace: string;
  travel_notes?: string;
}

export interface OnboardingResponse {
  profile: TravellerProfile;
  agent_response: AgentResponse;
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {};
  if (init?.body) {
    headers["Content-Type"] = "application/json";
  }
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...headers,
      ...(init?.headers as Record<string, string> | undefined),
    },
  });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/v1/health");
}

export function fetchSystemStatus(): Promise<SystemStatusResponse> {
  return requestJson<SystemStatusResponse>("/api/v1/system/status");
}

export function listTravellers(): Promise<TravellerProfile[]> {
  return requestJson<TravellerProfile[]>("/api/v1/travellers");
}

export function getTraveller(userId: string): Promise<TravellerProfile> {
  return requestJson<TravellerProfile>(`/api/v1/travellers/${userId}`);
}

export function updateTraveller(
  userId: string,
  payload: Partial<Pick<TravellerProfile, "full_name" | "home_city" | "preferred_currency">>
): Promise<TravellerProfile> {
  return requestJson<TravellerProfile>(`/api/v1/travellers/${userId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function submitOnboarding(payload: OnboardingPayload): Promise<OnboardingResponse> {
  return requestJson<OnboardingResponse>("/api/v1/travellers/onboarding", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function loadDemoTraveller(): Promise<OnboardingResponse> {
  return requestJson<OnboardingResponse>("/api/v1/travellers/demo-profile", {
    method: "POST",
  });
}

export function listPreferences(
  userId: string,
  sourceType?: PreferenceSourceType
): Promise<TravellerPreference[]> {
  const query = sourceType ? `?source_type=${sourceType}` : "";
  return requestJson<TravellerPreference[]>(`/api/v1/travellers/${userId}/preferences${query}`);
}

export function createPreference(
  userId: string,
  payload: {
    category: PreferenceCategory;
    key: string;
    value_json: Record<string, unknown>;
    source_type: PreferenceSourceType;
    confidence: number;
    evidence_text?: string;
  }
): Promise<TravellerPreference> {
  return requestJson<TravellerPreference>(`/api/v1/travellers/${userId}/preferences`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updatePreference(
  userId: string,
  prefId: string,
  payload: Partial<{
    value_json: Record<string, unknown>;
    source_type: PreferenceSourceType;
    confidence: number;
    evidence_text: string;
    is_active: boolean;
  }>
): Promise<TravellerPreference> {
  return requestJson<TravellerPreference>(
    `/api/v1/travellers/${userId}/preferences/${prefId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export function deletePreference(userId: string, prefId: string): Promise<void> {
  return requestJson<void>(`/api/v1/travellers/${userId}/preferences/${prefId}`, {
    method: "DELETE",
  });
}

export function inferPreferences(userId: string, notes: string): Promise<AgentResponse> {
  return requestJson<AgentResponse>(`/api/v1/travellers/${userId}/preferences/infer`, {
    method: "POST",
    body: JSON.stringify({ notes }),
  });
}
