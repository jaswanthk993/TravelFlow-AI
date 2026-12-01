import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { TravellerProvider, useTraveller } from "@/context/TravellerContext";
import { TripProvider } from "@/context/TripContext";
import { fetchHealth } from "@/lib/api";
import { AgentsPage } from "@/pages/AgentsPage";
import { ApprovalsPage } from "@/pages/ApprovalsPage";
import { AssistantPage } from "@/pages/AssistantPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { BudgetPage } from "@/pages/BudgetPage";
import { DisruptionsPage } from "@/pages/DisruptionsPage";
import { HistoryPage } from "@/pages/HistoryPage";
import { ItineraryPage } from "@/pages/ItineraryPage";
import { MapPage } from "@/pages/MapPage";
import { NotificationsPage } from "@/pages/NotificationsPage";
import { OnboardingPage } from "@/pages/OnboardingPage";
import { PreferencesPage } from "@/pages/PreferencesPage";
import { ProfilePage } from "@/pages/ProfilePage";
import { ReplanningPage } from "@/pages/ReplanningPage";
import { TripCreatePage } from "@/pages/TripCreatePage";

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
        <TripProvider>
          <BrowserRouter>
            <Routes>
              <Route element={<ShellWithStatus />}>
                <Route path="/" element={<DashboardPage />} />
                <Route path="/onboarding" element={<OnboardingPage />} />
                <Route path="/profile" element={<ProfilePage />} />
                <Route path="/preferences" element={<PreferencesPage />} />
                <Route path="/trips/new" element={<TripCreatePage />} />
                <Route path="/itinerary" element={<ItineraryPage />} />
                <Route path="/map" element={<MapPage />} />
                <Route path="/budget" element={<BudgetPage />} />
                <Route path="/assistant" element={<AssistantPage />} />
                <Route path="/disruptions" element={<DisruptionsPage />} />
                <Route path="/replanning" element={<ReplanningPage />} />
                <Route path="/approvals" element={<ApprovalsPage />} />
                <Route path="/notifications" element={<NotificationsPage />} />
                <Route path="/agents" element={<AgentsPage />} />
                <Route path="/history" element={<HistoryPage />} />
              </Route>
            </Routes>
      </BrowserRouter>
      </TripProvider>
      </TravellerProvider>
    </QueryClientProvider>
  );
}

export default App;
