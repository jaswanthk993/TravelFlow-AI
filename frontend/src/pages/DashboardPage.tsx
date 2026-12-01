import { useQuery } from "@tanstack/react-query";
import {
  CheckCircle2,
  Clock,
  Database,
  Layers,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTraveller } from "@/context/TravellerContext";
import { fetchHealth, fetchSystemStatus } from "@/lib/api";

export function DashboardPage() {
  const { activeTraveller } = useTraveller();
  const healthQuery = useQuery({
    queryKey: ["health"],
    queryFn: fetchHealth,
  });

  const statusQuery = useQuery({
    queryKey: ["system-status"],
    queryFn: fetchSystemStatus,
  });

  const handleRefresh = () => {
    void healthQuery.refetch();
    void statusQuery.refetch();
  };

  const isLoading = healthQuery.isLoading || statusQuery.isLoading;
  const hasError = healthQuery.isError || statusQuery.isError;
  const health = healthQuery.data;
  const system = statusQuery.data;

  return (
    <div className="space-y-8">
      {/* Hero Travel Banner */}
      <section className="relative overflow-hidden rounded-3xl border border-border/80 bg-gradient-to-br from-primary/10 via-card to-accent/60 p-6 sm:p-8">
        <div className="flex flex-col justify-between gap-6 md:flex-row md:items-center">
          <div className="max-w-2xl space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="default">Phase 5: Multi-Agent Orchestrator Live</Badge>
              <Badge variant="warning">Zero Paid External APIs</Badge>
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
              Welcome to TravelFlow AI
            </h1>
            <p className="text-sm leading-relaxed text-muted-foreground sm:text-base">
              Your personal autonomous travel companion for multi-day itinerary planning, smart
              budgeting, real-time disruption recovery, and human-approved replanning.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Link to={activeTraveller ? "/preferences" : "/onboarding"}>
              <Button>
                {activeTraveller ? "Manage Preferences" : "Start Onboarding"}
              </Button>
            </Link>
            <Button
              variant="outline"
              onClick={handleRefresh}
              disabled={healthQuery.isFetching || statusQuery.isFetching}
            >
              <RefreshCw
                className={`h-4 w-4 ${
                  healthQuery.isFetching || statusQuery.isFetching ? "animate-spin" : ""
                }`}
              />
              Refresh Live Status
            </Button>
          </div>
        </div>
      </section>

      {/* Live System Metrics */}
      {hasError && (
        <Card className="border-destructive/40 bg-destructive/5">
          <CardHeader>
            <CardTitle className="text-base text-destructive">Backend Connection Issue</CardTitle>
            <CardDescription>
              Unable to reach the FastAPI service. Start the backend server on port 8000 and refresh.
            </CardDescription>
          </CardHeader>
        </Card>
      )}

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>API & Database</span>
              <ShieldCheck className="h-4 w-4 text-primary" />
            </CardDescription>
            <CardTitle className="text-2xl">
              {isLoading ? "Checking..." : health?.database_connected ? "Connected" : "Offline"}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">
              Dialect: <span className="font-medium text-foreground">{health?.database_dialect ?? "—"}</span>{" "}
              • PostgreSQL compatible
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Relational Schema</span>
              <Database className="h-4 w-4 text-primary" />
            </CardDescription>
            <CardTitle className="text-2xl">
              {isLoading ? "—" : `${system?.table_count ?? 0} Tables`}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">
              Managed with Alembic migrations & strict foreign keys
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Dubai Demo Catalog</span>
              <Sparkles className="h-4 w-4 text-primary" />
            </CardDescription>
            <CardTitle className="text-2xl">
              {isLoading
                ? "—"
                : system?.synthetic_dataset_ready
                ? `${system.record_counts.places ?? 0} Places`
                : "Not Seeded"}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">
              {system?.record_counts.activities ?? 0} synthetic activities ready for Phase 3 planning
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Model Provider</span>
              <Layers className="h-4 w-4 text-primary" />
            </CardDescription>
            <CardTitle className="text-lg font-semibold">
              {health?.model_provider ?? "deterministic_local"}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">
              Pluggable interface ready for future LLM backends
            </p>
          </CardContent>
        </Card>
      </section>

      {/* Module Build Roadmap */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-foreground">Application Modules</h2>
            <p className="text-sm text-muted-foreground">
              Built iteratively with verified backend, database, and UI tests per phase.
            </p>
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {(system?.modules ?? []).map((mod) => {
            const isImplemented = mod.status === "implemented";
            return (
              <Card key={mod.key} className="flex flex-col justify-between">
                <CardHeader>
                  <div className="mb-2 flex items-center justify-between">
                    <Badge variant={isImplemented ? "success" : "muted"}>
                      {isImplemented ? (
                        <>
                          <CheckCircle2 className="h-3 w-3" /> Implemented
                        </>
                      ) : (
                        <>
                          <Clock className="h-3 w-3" /> Phase {mod.phase}
                        </>
                      )}
                    </Badge>
                  </div>
                  <CardTitle className="text-base">{mod.name}</CardTitle>
                  <CardDescription className="leading-relaxed">{mod.description}</CardDescription>
                </CardHeader>
                <CardContent className="pt-0">
                  {mod.key === "foundation" ? (
                    <span className="text-xs font-medium text-primary">
                      Active on this Dashboard
                    </span>
                  ) : (
                    <Link
                      to={
                        mod.key === "profile_preferences"
                          ? "/preferences"
                          : mod.key === "trip_planning"
                          ? "/trips/new"
                          : mod.key === "budget_maps"
                          ? "/budget"
                          : mod.key === "agent_orchestration"
                          ? "/assistant"
                          : mod.key === "disruption_monitoring"
                          ? "/disruptions"
                          : "/replanning"
                      }
                      className="text-xs font-medium text-primary hover:underline"
                    >
                      {isImplemented ? "Open module →" : `View Phase ${mod.phase} module details →`}
                    </Link>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      </section>

      {/* Verified Tables Snapshot */}
      {system && system.table_names.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Verified Database Tables ({system.table_count})</CardTitle>
            <CardDescription>
              Live schema inspection from SQLAlchemy / Alembic database connection.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-2">
              {system.table_names.map((table) => (
                <span
                  key={table}
                  className="rounded-lg border border-border bg-secondary/50 px-2.5 py-1 font-mono text-xs text-foreground"
                >
                  {table}
                </span>
              ))}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
