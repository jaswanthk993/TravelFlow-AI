import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { TravellerProvider, useTraveller } from "@/context/TravellerContext";
import { fetchHealth } from "@/lib/api";
import { DashboardPage } from "@/pages/DashboardPage";
import { ModuleRoadmapPage } from "@/pages/ModuleRoadmapPage";
import { OnboardingPage } from "@/pages/OnboardingPage";
import { PreferencesPage } from "@/pages/PreferencesPage";
import { ProfilePage } from "@/pages/ProfilePage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function ShellWithStatus() {
  const { data } = useQuery({
    queryKey: ["health"],
    queryFn: fetchHealth,
  });
  const { activeTraveller } = useTraveller();

  return (
    <AppShell
      backendConnected={data?.database_connected}
      modelProvider={data?.model_provider}
      activeTravellerName={activeTraveller?.full_name ?? null}
    />
  );
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <TravellerProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<ShellWithStatus />}>
              <Route path="/" element={<DashboardPage />} />
              <Route path="/onboarding" element={<OnboardingPage />} />
              <Route path="/profile" element={<ProfilePage />} />
              <Route path="/preferences" element={<PreferencesPage />} />
            <Route
              path="/trips/new"
              element={
                <ModuleRoadmapPage
                  title="Trip Creation"
                  phase={3}
                  summary="Create multi-day trips and launch constraint-aware itinerary generation."
                  plannedCapabilities={[
                    "Select destination, dates, traveller count, and INR budget",
                    "Generate a 5-day Dubai itinerary using NetworkX and OR-Tools",
                  ]}
                />
              }
            />
            <Route
              path="/itinerary"
              element={
                <ModuleRoadmapPage
                  title="Itinerary Management"
                  phase={3}
                  summary="Inspect day-by-day timelines, opening hours, travel times, and schedule conflicts."
                  plannedCapabilities={[
                    "View day-by-day activities with rationales and opening hours",
                    "Detect and highlight overlapping or infeasible schedule windows",
                  ]}
                />
              }
            />
            <Route
              path="/map"
              element={
                <ModuleRoadmapPage
                  title="Interactive Map"
                  phase={4}
                  summary="Explore places, daily routes, and travel distances on an interactive Leaflet map."
                  plannedCapabilities={[
                    "Plot all itinerary places with category pins",
                    "Draw daily route polylines and inspect travel-time estimates",
                  ]}
                />
              }
            />
            <Route
              path="/budget"
              element={
                <ModuleRoadmapPage
                  title="Budget Management"
                  phase={4}
                  summary="Track estimated vs. actual expenses, remaining ₹ budget, and cost-saving options."
                  plannedCapabilities={[
                    "Visualize category spend against ₹60,000 trip budget",
                    "Detect potential overruns and suggest cost adjustments",
                  ]}
                />
              }
            />
            <Route
              path="/assistant"
              element={
                <ModuleRoadmapPage
                  title="Personal Travel Assistant"
                  phase={5}
                  summary="Daily briefings, smart packing lists, reminders, and trip checklists."
                  plannedCapabilities={[
                    "Generate personalized packing lists and pre-trip checklists",
                    "Deliver concise daily schedule briefings",
                  ]}
                />
              }
            />
            <Route
              path="/disruptions"
              element={
                <ModuleRoadmapPage
                  title="Disruption Management"
                  phase={6}
                  summary="Simulate flight cancellations, enter manual disruption events, or upload notices."
                  plannedCapabilities={[
                    "Clearly label synthetic vs. manual vs. uploaded disruption sources",
                    "Identify all itinerary activities impacted by a flight change",
                  ]}
                />
              }
            />
            <Route
              path="/replanning"
              element={
                <ModuleRoadmapPage
                  title="Itinerary Replanning"
                  phase={7}
                  summary="Generate alternative schedules and compare original vs. revised itineraries side-by-side."
                  plannedCapabilities={[
                    "Recalculate travel times and budget deltas",
                    "Compare original v1 and proposed v2 before any changes are applied",
                  ]}
                />
              }
            />
            <Route
              path="/approvals"
              element={
                <ModuleRoadmapPage
                  title="Approval Management"
                  phase={7}
                  summary="Review, approve, or reject proposed itinerary updates with full version preservation."
                  plannedCapabilities={[
                    "Enforce human-in-the-loop approval before modifying confirmed itineraries",
                    "Preserve historical itinerary versions and decision notes",
                  ]}
                />
              }
            />
            <Route
              path="/notifications"
              element={
                <ModuleRoadmapPage
                  title="Notifications"
                  phase={6}
                  summary="Stay informed on disruption alerts, budget warnings, and pending approvals."
                  plannedCapabilities={["Unread alert tracking and quick deep-links to actions"]}
                />
              }
            />
            <Route
              path="/history"
              element={
                <ModuleRoadmapPage
                  title="Trip History"
                  phase={3}
                  summary="Browse past, active, and archived trips along with saved itinerary versions."
                  plannedCapabilities={["Review version lineage across v1, v2, and approved plans"]}
                />
              }
            />
            <Route
              path="/agents"
              element={
                <ModuleRoadmapPage
                  title="Agent Execution History"
                  phase={5}
                  summary="Inspect orchestrator runs, individual agent tasks, evidence, and audit logs."
                  plannedCapabilities={[
                    "Trace structured inputs, outputs, warnings, and tool calls per agent run",
                  ]}
                />
              }
            />
          </Route>
        </Routes>
      </BrowserRouter>
      </TravellerProvider>
    </QueryClientProvider>
  );
}

export default App;
