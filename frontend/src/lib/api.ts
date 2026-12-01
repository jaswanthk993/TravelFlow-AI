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

// --- Phase 4: Budget Management & Interactive Maps ---

export type ExpenseCategory =
  | "flights"
  | "accommodation"
  | "activities"
  | "food"
  | "shopping"
  | "transport"
  | "misc";

export interface ExpenseRecord {
  id: string;
  trip_id: string;
  budget_id: string;
  itinerary_item_id: string | null;
  category: string;
  description: string;
  amount_inr: number;
  expense_type: "estimated" | "actual";
  incurred_at: string | null;
  is_synthetic: boolean;
  created_at: string;
}

export interface CategoryBreakdown {
  category: string;
  allocated_inr: number;
  estimated_inr: number;
  actual_inr: number;
  remaining_vs_allocated_inr: number;
}

export interface CostSavingSuggestion {
  title: string;
  category: string;
  potential_savings_inr: number;
  rationale: string;
  target_item_id: string | null;
  replacement_activity_id: string | null;
}

export interface BudgetOverview {
  trip_id: string;
  trip_title: string;
  currency: string;
  total_budget_inr: number;
  estimated_total_inr: number;
  actual_spent_inr: number;
  remaining_estimated_inr: number;
  remaining_actual_inr: number;
  utilization_pct: number;
  alert_threshold_pct: number;
  is_over_budget: boolean;
  is_near_limit: boolean;
  category_breakdown: CategoryBreakdown[];
  expenses: ExpenseRecord[];
  suggestions: CostSavingSuggestion[];
}

export interface BudgetAnalysisResponse {
  overview: BudgetOverview;
  agent_response: AgentResponse;
}

export interface MapMarker {
  item_id: string;
  place_id: string;
  place_name: string;
  title: string;
  category: string;
  day_number: number;
  start_time: string;
  end_time: string;
  latitude: number;
  longitude: number;
  estimated_cost_inr: number;
  travel_time_minutes: number;
  status: string;
  is_synthetic: boolean;
}

export interface MapDayRoute {
  day_number: number;
  date: string;
  theme: string | null;
  total_distance_km: number;
  total_transit_minutes: number;
  coordinates: [number, number][];
  markers: MapMarker[];
}

export interface TripMapData {
  trip_id: string;
  trip_title: string;
  destination_name: string;
  center_lat: number;
  center_lon: number;
  total_distance_km: number;
  total_transit_minutes: number;
  day_routes: MapDayRoute[];
  markers: MapMarker[];
}

export function getTripBudget(tripId: string): Promise<BudgetOverview> {
  return requestJson<BudgetOverview>(`/api/v1/trips/${tripId}/budget`);
}

export function analyzeTripBudget(tripId: string): Promise<BudgetAnalysisResponse> {
  return requestJson<BudgetAnalysisResponse>(`/api/v1/trips/${tripId}/budget/analyze`, {
    method: "POST",
  });
}

export function addTripExpense(
  tripId: string,
  payload: {
    category: ExpenseCategory;
    description: string;
    amount_inr: number;
    expense_type: "estimated" | "actual";
  }
): Promise<ExpenseRecord> {
  return requestJson<ExpenseRecord>(`/api/v1/trips/${tripId}/expenses`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function deleteTripExpense(tripId: string, expenseId: string): Promise<void> {
  return requestJson<void>(`/api/v1/trips/${tripId}/expenses/${expenseId}`, {
    method: "DELETE",
  });
}

export function getTripMap(tripId: string): Promise<TripMapData> {
  return requestJson<TripMapData>(`/api/v1/trips/${tripId}/map`);
}

// --- Phase 5: Multi-Agent Orchestration & Travel Assistant ---

export interface AgentSpec {
  name: string;
  display_name: string;
  role: string;
  capabilities: string[];
  allowed_tools: string[];
  status: string;
}

export interface ToolSpec {
  name: string;
  owner_agent: string;
  description: string;
  mutates_state: boolean;
  requires_approval: boolean;
}

export interface RegistryOverview {
  agents: AgentSpec[];
  tools: ToolSpec[];
}

export interface AgentTaskRecord {
  id: string;
  agent_name: string;
  task_name: string;
  sequence_order: number;
  status: string;
  input_json: Record<string, unknown>;
  output_json: Record<string, unknown>;
  evidence_json: Record<string, unknown>[];
  warnings_json: string[];
  confidence: number | null;
  requires_approval: boolean;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface AgentRunRecord {
  id: string;
  trip_id: string | null;
  user_id: string | null;
  trigger_type: string;
  user_request: string;
  orchestrator_plan_json: Record<string, unknown>;
  status: string;
  final_summary: string | null;
  started_at: string;
  completed_at: string | null;
  tasks: AgentTaskRecord[];
}

export interface AuditLogRecord {
  id: string;
  user_id: string | null;
  trip_id: string | null;
  agent_run_id: string | null;
  actor_type: string;
  actor_name: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  source_label: string;
  evidence_json: Record<string, unknown>;
  created_at: string;
}

export interface AssistantBriefing {
  trip_id: string;
  trip_title: string;
  destination: string;
  summary: string;
  daily_schedules: {
    day_number: number;
    date: string;
    theme: string;
    headline: string;
    schedule: {
      time: string;
      title: string;
      type: string;
      status: string;
      estimated_cost_inr: number;
    }[];
  }[];
  packing_list: { category: string; items: string[] }[];
  checklist: { id: string; label: string; priority: string }[];
  reminders: { when: string; title: string; detail: string }[];
  is_synthetic: boolean;
  agent_response: AgentResponse;
}

export function getOrchestratorRegistry(): Promise<RegistryOverview> {
  return requestJson<RegistryOverview>("/api/v1/orchestrator/registry");
}

export function listOrchestratorRuns(tripId?: string): Promise<AgentRunRecord[]> {
  const q = tripId ? `?trip_id=${encodeURIComponent(tripId)}` : "";
  return requestJson<AgentRunRecord[]>(`/api/v1/orchestrator/runs${q}`);
}

export function triggerOrchestratorRun(payload: {
  trigger_type: string;
  user_request: string;
  trip_id?: string;
  user_id?: string;
}): Promise<AgentRunRecord> {
  return requestJson<AgentRunRecord>("/api/v1/orchestrator/runs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getTripAssistantBriefing(tripId: string): Promise<AssistantBriefing> {
  return requestJson<AssistantBriefing>(`/api/v1/trips/${tripId}/assistant`);
}

export function listAuditLogs(tripId?: string): Promise<AuditLogRecord[]> {
  const q = tripId ? `?trip_id=${encodeURIComponent(tripId)}` : "";
  return requestJson<AuditLogRecord[]>(`/api/v1/audit-logs${q}`);
}

// --- Phase 6: Disruption Monitoring & Notifications ---

export interface TravelEventRecord {
  id: string;
  trip_id: string;
  event_type: string;
  provider_ref: string | null;
  title: string;
  description: string | null;
  status: string;
  source_kind: "synthetic" | "manual_input" | "uploaded_document" | "verified_live" | string;
  evidence_summary: string | null;
  is_synthetic: boolean;
  created_at: string;
}

export interface AffectedItemSummary {
  item_id: string;
  day_number: number;
  title: string;
  item_type: string;
  start_time: string;
  end_time: string;
  estimated_cost_inr: number;
}

export interface DisruptionCaseRecord {
  id: string;
  trip_id: string;
  travel_event_id: string;
  severity: string;
  status: string;
  summary: string;
  affected_item_ids_json: string[];
  impact_analysis_json: Record<string, unknown>;
  created_at: string;
  travel_event: TravelEventRecord;
  affected_items: AffectedItemSummary[];
}

export interface DisruptionReportResponse {
  disruption_case: DisruptionCaseRecord;
  agent_response: AgentResponse;
}

export interface NotificationRecord {
  id: string;
  user_id: string;
  trip_id: string | null;
  category: string;
  severity: string;
  title: string;
  message: string;
  is_read: boolean;
  action_url: string | null;
  created_at: string;
}

export function listTripDisruptions(tripId: string): Promise<DisruptionCaseRecord[]> {
  return requestJson<DisruptionCaseRecord[]>(`/api/v1/trips/${tripId}/disruptions`);
}

export function simulateFlightDisruption(
  tripId: string,
  payload: {
    flight_ref: string;
    status: "cancelled" | "delayed";
    delay_minutes: number;
    reason: string;
  }
): Promise<DisruptionReportResponse> {
  return requestJson<DisruptionReportResponse>(`/api/v1/trips/${tripId}/disruptions/simulate`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function submitManualDisruption(
  tripId: string,
  payload: {
    event_type: "flight_status" | "weather" | "venue_closure" | "manual_alert";
    title: string;
    description: string;
    status: "delayed" | "cancelled" | "advisory";
    provider_ref?: string;
    day_number?: number;
    severity: "low" | "medium" | "high" | "critical";
  }
): Promise<DisruptionReportResponse> {
  return requestJson<DisruptionReportResponse>(`/api/v1/trips/${tripId}/disruptions/manual`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function uploadCancellationNotice(
  tripId: string,
  file: File
): Promise<DisruptionReportResponse> {
  const formData = new FormData();
  formData.append("file", file);
  const response = await fetch(`${API_BASE}/api/v1/trips/${tripId}/disruptions/upload`, {
    method: "POST",
    body: formData,
  });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return response.json() as Promise<DisruptionReportResponse>;
}

export function listNotifications(userId?: string): Promise<NotificationRecord[]> {
  const q = userId ? `?user_id=${encodeURIComponent(userId)}` : "";
  return requestJson<NotificationRecord[]>(`/api/v1/notifications${q}`);
}

export function markNotificationRead(notificationId: string): Promise<NotificationRecord> {
  return requestJson<NotificationRecord>(`/api/v1/notifications/${notificationId}/read`, {
    method: "PATCH",
  });
}

// --- Phase 7: Itinerary Replanning & Approvals ---

export interface ComparisonChangeItem {
  day_number: number;
  change_type: "removed" | "rescheduled" | "added" | string;
  title: string;
  original_time: string;
  new_time: string;
  cost_delta_inr: number;
}

export interface ComparisonDiff {
  original_version_id: string;
  original_version_number: number;
  proposed_version_id: string;
  proposed_version_number: number;
  original_cost_inr: number;
  proposed_cost_inr: number;
  cost_delta_inr: number;
  original_transit_minutes: number;
  estimated_time_delta_minutes: number;
  changes: ComparisonChangeItem[];
  is_synthetic: boolean;
}

export interface RecoveryOptionRecord {
  id: string;
  disruption_case_id: string;
  trip_id: string;
  proposed_version_id: string | null;
  proposed_version_number: number | null;
  approval_id: string | null;
  title: string;
  strategy: string;
  description: string;
  estimated_cost_delta_inr: number;
  estimated_time_delta_minutes: number;
  comparison_diff_json: ComparisonDiff;
  confidence: number;
  is_recommended: boolean;
  is_synthetic: boolean;
  status: string;
  created_at: string;
}

export interface ReplanGenerationResponse {
  disruption_case_id: string;
  options: RecoveryOptionRecord[];
  agent_response: AgentResponse;
}

export interface ApprovalRecord {
  id: string;
  trip_id: string;
  disruption_case_id: string | null;
  recovery_option_id: string | null;
  proposed_version_id: string | null;
  action_type: string;
  title: string;
  description: string;
  requested_by_agent: string;
  status: "pending" | "approved" | "rejected" | "expired" | string;
  decision_note: string | null;
  decided_at: string | null;
  payload_json: Record<string, unknown>;
  created_at: string;
  comparison_diff: ComparisonDiff | null;
}

export function generateRecoveryOptions(
  tripId: string,
  disruptionCaseId: string
): Promise<ReplanGenerationResponse> {
  return requestJson<ReplanGenerationResponse>(`/api/v1/trips/${tripId}/replan`, {
    method: "POST",
    body: JSON.stringify({ disruption_case_id: disruptionCaseId }),
  });
}

export function listRecoveryOptions(tripId: string): Promise<RecoveryOptionRecord[]> {
  return requestJson<RecoveryOptionRecord[]>(`/api/v1/trips/${tripId}/recovery-options`);
}

export function listApprovals(tripId?: string): Promise<ApprovalRecord[]> {
  const q = tripId ? `?trip_id=${encodeURIComponent(tripId)}` : "";
  return requestJson<ApprovalRecord[]>(`/api/v1/approvals${q}`);
}

export function decideApproval(
  approvalId: string,
  decision: "approved" | "rejected",
  decisionNote?: string
): Promise<ApprovalRecord> {
  return requestJson<ApprovalRecord>(`/api/v1/approvals/${approvalId}/decide`, {
    method: "POST",
    body: JSON.stringify({ decision, decision_note: decisionNote || undefined }),
  });
}
