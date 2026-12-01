"""Agent Registry and Tool Registry for TravelFlow AI."""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List


@dataclass
class ToolSpec:
    name: str
    owner_agent: str
    description: str
    mutates_state: bool = False
    requires_approval: bool = False


@dataclass
class AgentSpec:
    name: str
    display_name: str
    role: str
    capabilities: List[str] = field(default_factory=list)
    allowed_tools: List[str] = field(default_factory=list)
    status: str = "active"


class ToolRegistry:
    """Central catalog and guarded invoker for registered agent tools."""

    def __init__(self) -> None:
        self._specs: Dict[str, ToolSpec] = {}
        self._handlers: Dict[str, Callable[..., Any]] = {}

    def register(self, spec: ToolSpec, handler: Callable[..., Any] | None = None) -> None:
        self._specs[spec.name] = spec
        if handler is not None:
            self._handlers[spec.name] = handler

    def list_tools(self) -> List[ToolSpec]:
        return list(self._specs.values())

    def get_spec(self, name: str) -> ToolSpec | None:
        return self._specs.get(name)

    def invoke(self, name: str, *args: Any, **kwargs: Any) -> Any:
        if name not in self._handlers:
            raise KeyError(f"Tool '{name}' is not bound to an executable handler.")
        return self._handlers[name](*args, **kwargs)


class AgentRegistry:
    """Central catalog of all six specialised TravelFlow AI agents."""

    def __init__(self) -> None:
        self._agents: Dict[str, AgentSpec] = {}

    def register(self, spec: AgentSpec) -> None:
        self._agents[spec.name] = spec

    def list_agents(self) -> List[AgentSpec]:
        return list(self._agents.values())

    def get(self, name: str) -> AgentSpec | None:
        return self._agents.get(name)


def build_default_registries() -> tuple[AgentRegistry, ToolRegistry]:
    agent_reg = AgentRegistry()
    tool_reg = ToolRegistry()

    tools = [
        ToolSpec("get_traveller_profile", "personal_preference_agent", "Read traveller profile", False),
        ToolSpec("upsert_preference", "personal_preference_agent", "Create or update explicit/inferred preference", True),
        ToolSpec("delete_preference", "personal_preference_agent", "Delete a stored traveller preference", True),
        ToolSpec("create_trip_record", "trip_planning_agent", "Create trip and initial budget record", True),
        ToolSpec("save_itinerary_version", "trip_planning_agent", "Persist versioned multi-day itinerary", True),
        ToolSpec("detect_schedule_conflicts", "trip_planning_agent", "Check time, opening hours, and budget conflicts", False),
        ToolSpec("analyze_budget_ledger", "budget_management_agent", "Compute estimated vs actual spend and savings", False),
        ToolSpec("record_expense", "budget_management_agent", "Add estimated or actual expense entry", True),
        ToolSpec("generate_travel_briefing", "personal_travel_assistant_agent", "Build packing list, checklist, reminders, and daily schedule", False),
        ToolSpec("ingest_travel_event", "disruption_monitoring_agent", "Record flight/disruption event and find affected items", True),
        ToolSpec("propose_recovery_options", "itinerary_replanning_agent", "Generate alternative itinerary versions for approval", True, True),
    ]
    for t in tools:
        tool_reg.register(t)

    agents = [
        AgentSpec(
            name="personal_preference_agent",
            display_name="Personal Preference Agent",
            role="Manages explicit and inferred traveller preferences",
            capabilities=["profile_management", "explicit_vs_inferred_tracking", "note_inference"],
            allowed_tools=["get_traveller_profile", "upsert_preference", "delete_preference"],
            status="active",
        ),
        AgentSpec(
            name="trip_planning_agent",
            display_name="Trip Planning Agent",
            role="Builds constraint-aware multi-day itineraries with NetworkX and OR-Tools",
            capabilities=["route_optimization", "cp_sat_scheduling", "conflict_detection", "explainability"],
            allowed_tools=["create_trip_record", "save_itinerary_version", "detect_schedule_conflicts"],
            status="active",
        ),
        AgentSpec(
            name="budget_management_agent",
            display_name="Budget Management Agent",
            role="Tracks expenses, detects overruns, and recommends cost-saving swaps",
            capabilities=["expense_tracking", "overrun_detection", "cost_saving_suggestions"],
            allowed_tools=["analyze_budget_ledger", "record_expense"],
            status="active",
        ),
        AgentSpec(
            name="disruption_monitoring_agent",
            display_name="Disruption Monitoring Agent",
            role="Processes flight cancellations, manual alerts, and uploaded notices",
            capabilities=["synthetic_flight_simulation", "notice_parsing", "impact_analysis"],
            allowed_tools=["ingest_travel_event"],
            status="active",
        ),
        AgentSpec(
            name="itinerary_replanning_agent",
            display_name="Itinerary Replanning Agent",
            role="Generates alternative recovery itineraries requiring human approval",
            capabilities=["recovery_option_generation", "version_diff", "approval_gating"],
            allowed_tools=["propose_recovery_options", "save_itinerary_version"],
            status="active",
        ),
        AgentSpec(
            name="personal_travel_assistant_agent",
            display_name="Personal Travel Assistant Agent",
            role="Produces daily schedules, packing lists, checklists, reminders, and summaries",
            capabilities=["daily_briefings", "packing_lists", "checklists", "reminders", "trip_summary"],
            allowed_tools=["generate_travel_briefing"],
            status="active",
        ),
    ]
    for a in agents:
        agent_reg.register(a)

    return agent_reg, tool_reg
