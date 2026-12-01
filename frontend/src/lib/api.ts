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

// --- Phase 3: Destinations, Trips & Itineraries ---

export interface Destination {
  id: string;
  name: string;
  country: string;
  city: string;
  timezone: string;
  currency: string;
  latitude: number;
  longitude: number;
  description: string | null;
  is_synthetic: boolean;
  place_count: number;
  activity_count: number;
}

export interface ItineraryItem {
  id: string;
  itinerary_day_id: string;
  activity_id: string | null;
  place_id: string | null;
  place_name: string | null;
  category: string | null;
  latitude: number | null;
  longitude: number | null;
  open_time: string | null;
  close_time: string | null;
  title: string;
  item_type: string;
  start_time: string;
  end_time: string;
  sort_order: number;
  travel_time_minutes: number;
  estimated_cost_inr: number;
  status: string;
  booking_status: string;
  rationale: string | null;
  is_synthetic: boolean;
}

export interface ItineraryDay {
  id: string;
  day_number: number;
  date: string;
  theme: string | null;
  notes: string | null;
  items: ItineraryItem[];
}

export interface ItineraryVersionSummary {
  id: string;
  version_number: number;
  parent_version_id: string | null;
  status: string;
  change_summary: string | null;
  created_by_agent: string | null;
  total_estimated_cost_inr: number;
  is_locked: boolean;
  created_at: string;
}

export interface ScheduleConflict {
  conflict_type: string;
  severity: string;
  day_number: number | null;
  item_ids: string[];
  message: string;
}

export interface TripSummary {
  id: string;
  user_id: string;
  destination_id: string;
  destination_name: string;
  title: string;
  status: string;
  start_date: string;
  end_date: string;
  duration_days: number;
  traveller_count: number;
  budget_limit_inr: number;
  active_version_id: string | null;
  version_count: number;
  total_estimated_cost_inr: number;
  is_synthetic: boolean;
  created_at: string;
}

export interface TripDetail {
  trip: TripSummary;
  active_version: ItineraryVersionSummary | null;
  versions: ItineraryVersionSummary[];
  days: ItineraryDay[];
  conflicts: ScheduleConflict[];
  route_metrics: {
    total_transit_minutes?: number;
    total_distance_km?: number;
  };
}

export interface TripGenerationResponse {
  detail: TripDetail;
  agent_response: AgentResponse;
}

export function listDestinations(): Promise<Destination[]> {
  return requestJson<Destination[]>("/api/v1/destinations");
}

export function listTrips(userId?: string): Promise<TripSummary[]> {
  const q = userId ? `?user_id=${encodeURIComponent(userId)}` : "";
  return requestJson<TripSummary[]>(`/api/v1/trips${q}`);
}

export function createTrip(payload: {
  user_id: string;
  destination_id: string;
  title: string;
  start_date: string;
  duration_days: number;
  traveller_count: number;
  budget_limit_inr: number;
  notes?: string;
}): Promise<TripGenerationResponse> {
  return requestJson<TripGenerationResponse>("/api/v1/trips", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function createDemoDubaiTrip(userId?: string): Promise<TripGenerationResponse> {
  return requestJson<TripGenerationResponse>("/api/v1/trips/demo-dubai", {
    method: "POST",
    body: JSON.stringify({ user_id: userId ?? null }),
  });
}

export function getTripDetail(tripId: string, versionId?: string): Promise<TripDetail> {
  const q = versionId ? `?version_id=${encodeURIComponent(versionId)}` : "";
  return requestJson<TripDetail>(`/api/v1/trips/${tripId}${q}`);
}

export function regenerateItinerary(tripId: string): Promise<TripGenerationResponse> {
  return requestJson<TripGenerationResponse>(`/api/v1/trips/${tripId}/generate`, {
    method: "POST",
  });
}

export function addItineraryItem(
  tripId: string,
  payload: {
    day_number: number;
    title: string;
    item_type: "activity" | "meal" | "transit" | "buffer";
    start_time: string;
    end_time: string;
    estimated_cost_inr: number;
    travel_time_minutes: number;
    rationale?: string;
  }
): Promise<TripDetail> {
  return requestJson<TripDetail>(`/api/v1/trips/${tripId}/items`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateItineraryItem(
  tripId: string,
  itemId: string,
  payload: { start_time?: string; end_time?: string; status?: string }
): Promise<TripDetail> {
  return requestJson<TripDetail>(`/api/v1/trips/${tripId}/items/${itemId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
