import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, Play, ShieldCheck, Wrench } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTraveller } from "@/context/TravellerContext";
import { useTrip } from "@/context/TripContext";
import {
  getOrchestratorRegistry,
  listAuditLogs,
  listOrchestratorRuns,
  triggerOrchestratorRun,
} from "@/lib/api";

export function AgentsPage() {
  const queryClient = useQueryClient();
  const { activeTraveller } = useTraveller();
  const { activeTripId } = useTrip();

  const [triggerType, setTriggerType] = useState("budget_review");
  const [userRequest, setUserRequest] = useState(
    "Review my Dubai trip budget, check cost savings, and prepare my travel checklist."
  );
  const [feedback, setFeedback] = useState<string | null>(null);

  const registryQuery = useQuery({
    queryKey: ["orchestrator-registry"],
    queryFn: getOrchestratorRegistry,
  });

  const runsQuery = useQuery({
    queryKey: ["orchestrator-runs", activeTripId ?? "all"],
    queryFn: () => listOrchestratorRuns(activeTripId ?? undefined),
  });

  const auditsQuery = useQuery({
    queryKey: ["audit-logs", activeTripId ?? "all"],
    queryFn: () => listAuditLogs(activeTripId ?? undefined),
  });

  const runMutation = useMutation({
    mutationFn: () =>
      triggerOrchestratorRun({
        trigger_type: triggerType,
        user_request: userRequest.trim(),
        trip_id: activeTripId ?? undefined,
        user_id: activeTraveller?.id,
      }),
    onSuccess: (run) => {
      setFeedback(
        `Orchestrator run finished with status '${run.status}' across ${run.tasks.length} agent task(s).`
      );
      void queryClient.invalidateQueries({ queryKey: ["orchestrator-runs"] });
      void queryClient.invalidateQueries({ queryKey: ["audit-logs"] });
    },
    onError: (err: Error) => setFeedback(err.message),
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!userRequest.trim()) return;
    runMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">
          Agent Execution History & Orchestrator
        </h1>
        <p className="text-sm text-muted-foreground">
          Inspect the central multi-agent orchestrator, registered specialised agents, task traces,
          and audit trail.
        </p>
      </div>

      {/* Trigger Orchestrator Run */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Play className="h-4 w-4 text-primary" /> Run Central Orchestrator Workflow
          </CardTitle>
          <CardDescription>
            Dispatches structured tasks across the registered specialised agents and records full
            evidence.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="space-y-1">
                <label htmlFor="orch-trigger" className="text-xs font-medium">
                  Workflow Preset
                </label>
                <select
                  id="orch-trigger"
                  value={triggerType}
                  onChange={(e) => setTriggerType(e.target.value)}
                  className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
                >
                  <option value="budget_review">Budget & Assistant Review</option>
                  <option value="assistant_briefing">Travel Assistant Briefing</option>
                  <option value="plan_and_budget">Full Plan + Budget + Assistant</option>
                  <option value="custom_request">Auto-Route Custom Request</option>
                </select>
              </div>
              <div className="space-y-1 sm:col-span-2">
                <label htmlFor="orch-req" className="text-xs font-medium">
                  Request Prompt
                </label>
                <input
                  id="orch-req"
                  type="text"
                  value={userRequest}
                  onChange={(e) => setUserRequest(e.target.value)}
                  className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
                  required
                />
              </div>
            </div>
            <Button type="submit" size="sm" disabled={runMutation.isPending}>
              <Bot className="h-4 w-4" />
              {runMutation.isPending ? "Orchestrating..." : "Execute Multi-Agent Run"}
            </Button>
            {feedback && (
              <p className="text-xs font-medium text-primary">{feedback}</p>
            )}
          </form>
        </CardContent>
      </Card>

      {/* Registered Agents */}
      <section className="space-y-3">
        <h2 className="text-lg font-semibold text-foreground">
          Registered Specialised Agents ({registryQuery.data?.agents.length ?? 6})
        </h2>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {(registryQuery.data?.agents ?? []).map((agent) => (
            <Card key={agent.name}>
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="success">{agent.status}</Badge>
                  <span className="font-mono text-[11px] text-muted-foreground">{agent.name}</span>
                </div>
                <CardTitle className="text-base">{agent.display_name}</CardTitle>
                <CardDescription>{agent.role}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                <div className="flex flex-wrap gap-1">
                  {agent.allowed_tools.map((tool) => (
                    <span
                      key={tool}
                      className="inline-flex items-center gap-1 rounded-md bg-secondary px-2 py-0.5 font-mono text-[11px]"
                    >
                      <Wrench className="h-2.5 w-2.5" /> {tool}
                    </span>
                  ))}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </section>

      {/* Recent Runs */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            Recent Orchestrator Runs ({runsQuery.data?.length ?? 0})
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {(runsQuery.data ?? []).length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No orchestrator runs recorded yet. Trigger a workflow above to inspect multi-agent
              execution traces.
            </p>
          ) : (
            (runsQuery.data ?? []).map((run) => (
              <div
                key={run.id}
                className="space-y-3 rounded-2xl border border-border/80 bg-background/70 p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge
                      variant={
                        run.status === "completed"
                          ? "success"
                          : run.status === "failed"
                          ? "warning"
                          : "default"
                      }
                    >
                      {run.status}
                    </Badge>
                    <span className="font-mono text-xs text-muted-foreground">
                      {run.trigger_type}
                    </span>
                  </div>
                  <span className="text-xs text-muted-foreground">
                    {run.tasks.length} task(s)
                  </span>
                </div>
                <p className="text-sm font-medium text-foreground">{run.user_request}</p>
                {run.final_summary && (
                  <p className="text-xs text-muted-foreground">{run.final_summary}</p>
                )}

                <div className="space-y-2 border-t border-border/60 pt-2">
                  {run.tasks.map((t) => (
                    <div
                      key={t.id}
                      className="flex flex-col justify-between gap-1 rounded-xl bg-secondary/40 px-3 py-2 text-xs sm:flex-row sm:items-center"
                    >
                      <div>
                        <span className="font-semibold text-foreground">
                          #{t.sequence_order} {t.agent_name}
                        </span>{" "}
                        <span className="text-muted-foreground">({t.task_name})</span>
                        {t.error_message && (
                          <div className="text-destructive">{t.error_message}</div>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        {t.confidence !== null && (
                          <span className="text-muted-foreground">
                            {Math.round(t.confidence * 100)}% conf.
                          </span>
                        )}
                        <Badge variant={t.status === "completed" ? "success" : "warning"}>
                          {t.status}
                        </Badge>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {/* Audit Log Trail */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <ShieldCheck className="h-4 w-4 text-primary" />
            Recent Audit Logs ({auditsQuery.data?.length ?? 0})
          </CardTitle>
        </CardHeader>
        <CardContent className="divide-y divide-border/60">
          {(auditsQuery.data ?? []).slice(0, 15).map((log) => (
            <div key={log.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="muted">{log.actor_type}</Badge>
                <span className="font-semibold text-foreground">{log.actor_name}</span>
                <span className="font-mono text-primary">{log.action}</span>
                <span className="text-muted-foreground">on {log.entity_type}</span>
              </div>
              <Badge variant="muted" className="text-[11px]">
                {log.source_label}
              </Badge>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
