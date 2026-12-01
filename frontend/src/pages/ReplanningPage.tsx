import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  GitCompare,
  Plane,
  Sparkles,
  XCircle,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTrip } from "@/context/TripContext";
import {
  decideApproval,
  generateRecoveryOptions,
  listRecoveryOptions,
  listTripDisruptions,
  type RecoveryOptionRecord,
} from "@/lib/api";

export function ReplanningPage() {
  const queryClient = useQueryClient();
  const { trips, activeTripId, setActiveTripId } = useTrip();
  const [selectedCaseId, setSelectedCaseId] = useState<string>("");
  const [confirmTarget, setConfirmTarget] = useState<{
    approvalId: string;
    decision: "approved" | "rejected";
    title: string;
  } | null>(null);
  const [decisionNote, setDecisionNote] = useState("");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const disruptionsQuery = useQuery({
    queryKey: ["trip-disruptions", activeTripId],
    queryFn: () => listTripDisruptions(activeTripId!),
    enabled: Boolean(activeTripId),
  });

  const optionsQuery = useQuery({
    queryKey: ["recovery-options", activeTripId],
    queryFn: () => listRecoveryOptions(activeTripId!),
    enabled: Boolean(activeTripId),
  });

  const cases = disruptionsQuery.data ?? [];
  const activeCaseId = selectedCaseId || cases[0]?.id || "";

  const refreshAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["recovery-options", activeTripId] });
    void queryClient.invalidateQueries({ queryKey: ["trip-disruptions", activeTripId] });
    void queryClient.invalidateQueries({ queryKey: ["trip-detail", activeTripId] });
    void queryClient.invalidateQueries({ queryKey: ["trip-budget", activeTripId] });
    void queryClient.invalidateQueries({ queryKey: ["approvals"] });
    void queryClient.invalidateQueries({ queryKey: ["trips"] });
  };

  const replanMutation = useMutation({
    mutationFn: () => generateRecoveryOptions(activeTripId!, activeCaseId),
    onSuccess: (resp) => {
      setFeedback({
        type: "ok",
        text: `Generated ${resp.options.length} alternative recovery itineraries. Review the comparison below and approve or reject.`,
      });
      refreshAll();
    },
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  const decideMutation = useMutation({
    mutationFn: ({
      approvalId,
      decision,
      note,
    }: {
      approvalId: string;
      decision: "approved" | "rejected";
      note: string;
    }) => decideApproval(approvalId, decision, note),
    onSuccess: (updated) => {
      setConfirmTarget(null);
      setDecisionNote("");
      setFeedback({
        type: "ok",
        text:
          updated.status === "approved"
            ? "Approved revised itinerary! Active trip version updated while previous version remains preserved."
            : "Rejected proposed change. Your original confirmed itinerary remains intact.",
      });
      refreshAll();
    },
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  if (!activeTripId || trips.length === 0) {
    return (
      <Card className="mx-auto max-w-2xl">
        <CardHeader>
          <CardTitle>No Active Trip for Replanning</CardTitle>
          <CardDescription>
            Create a trip and log or simulate a disruption first to compare alternative schedules.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Link to="/trips/new">
            <Button>
              <Plane className="h-4 w-4" /> Plan a Trip
            </Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  const options = optionsQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-foreground">
              Itinerary Replanning
            </h1>
            <Badge variant="default">Agent 5 • Approval-Gated</Badge>
          </div>
          <p className="text-sm text-muted-foreground">
            Compare original vs. revised schedules side-by-side. No changes overwrite your master
            itinerary without explicit approval.
          </p>
        </div>

        {trips.length > 1 && (
          <select
            aria-label="Select trip for replanning"
            value={activeTripId}
            onChange={(e) => {
              setSelectedCaseId("");
              setActiveTripId(e.target.value);
            }}
            className="rounded-xl border border-input bg-card px-3 py-2 text-sm"
          >
            {trips.map((t) => (
              <option key={t.id} value={t.id}>
                {t.title}
              </option>
            ))}
          </select>
        )}
      </div>

      {feedback && (
        <div
          className={`rounded-xl border px-4 py-3 text-sm ${
            feedback.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-destructive/40 bg-destructive/10 text-destructive"
          }`}
        >
          {feedback.text}
        </div>
      )}

      {/* Disruption Case Selector & Generate */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <GitCompare className="h-4 w-4 text-primary" /> Generate Alternative Schedules
          </CardTitle>
          <CardDescription>
            Select a detected disruption case to generate revised candidate versions.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {cases.length === 0 ? (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-sm text-muted-foreground">
                No disruptions detected on this trip yet.
              </p>
              <Link to="/disruptions">
                <Button size="sm" variant="outline">
                  <AlertTriangle className="h-4 w-4" /> Go to Disruptions
                </Button>
              </Link>
            </div>
          ) : (
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
              <select
                aria-label="Select disruption case"
                value={activeCaseId}
                onChange={(e) => setSelectedCaseId(e.target.value)}
                className="flex-1 rounded-xl border border-input bg-background px-3 py-2 text-sm"
              >
                {cases.map((c) => (
                  <option key={c.id} value={c.id}>
                    [{c.status}] {c.travel_event.title} ({c.affected_items.length} affected)
                  </option>
                ))}
              </select>
              <Button
                onClick={() => replanMutation.mutate()}
                disabled={replanMutation.isPending || !activeCaseId}
              >
                <Sparkles className="h-4 w-4" />
                {replanMutation.isPending ? "Generating Options..." : "Generate Recovery Options"}
              </Button>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Approval Confirmation Dialog */}
      {confirmTarget && (
        <Card className="border-primary/40 bg-primary/5">
          <CardHeader className="pb-3">
            <CardTitle className="text-base">
              Confirm Decision: {confirmTarget.decision === "approved" ? "Approve" : "Reject"}{" "}
              {confirmTarget.title}
            </CardTitle>
            <CardDescription>
              {confirmTarget.decision === "approved"
                ? "Approving will activate this revised itinerary version while preserving the original version in Trip History."
                : "Rejecting will keep your original itinerary unchanged."}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <input
              type="text"
              aria-label="Decision note"
              value={decisionNote}
              onChange={(e) => setDecisionNote(e.target.value)}
              placeholder="Optional note (e.g., Approved afternoon flight shift)"
              className="w-full rounded-xl border border-input bg-card px-3 py-2 text-sm"
            />
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                onClick={() =>
                  decideMutation.mutate({
                    approvalId: confirmTarget.approvalId,
                    decision: confirmTarget.decision,
                    note: decisionNote.trim(),
                  })
                }
                disabled={decideMutation.isPending}
              >
                Confirm {confirmTarget.decision === "approved" ? "Approval" : "Rejection"}
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setConfirmTarget(null)}>
                Cancel
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Side-by-Side Original vs Revised Comparison */}
      <div className="space-y-5">
        {options.map((opt: RecoveryOptionRecord) => {
          const diff = opt.comparison_diff_json;
          return (
            <Card key={opt.id} className="overflow-hidden">
              <CardHeader className="border-b border-border/60 bg-secondary/30">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    {opt.is_recommended && <Badge variant="success">Recommended</Badge>}
                    {opt.is_synthetic && <Badge variant="warning">Synthetic Option</Badge>}
                    <Badge variant="muted">
                      v{diff.original_version_number} → v{diff.proposed_version_number}
                    </Badge>
                    <Badge variant={opt.status === "approved" ? "success" : "muted"}>
                      {opt.status}
                    </Badge>
                  </div>
                  <span className="text-xs text-muted-foreground">
                    Confidence: {Math.round(opt.confidence * 100)}%
                  </span>
                </div>
                <CardTitle className="mt-1 text-lg">{opt.title}</CardTitle>
                <CardDescription>{opt.description}</CardDescription>
              </CardHeader>

              <CardContent className="space-y-4 pt-5">
                {/* Original vs Revised Metrics */}
                <div className="grid gap-4 sm:grid-cols-3">
                  <div className="rounded-xl border border-border/70 bg-background/70 p-3">
                    <div className="text-xs text-muted-foreground">Original (v{diff.original_version_number})</div>
                    <div className="text-lg font-bold">
                      ₹{Number(diff.original_cost_inr ?? 0).toLocaleString("en-IN")}
                    </div>
                  </div>
                  <div className="rounded-xl border border-border/70 bg-background/70 p-3">
                    <div className="text-xs text-muted-foreground">Revised (v{diff.proposed_version_number})</div>
                    <div className="text-lg font-bold">
                      ₹{Number(diff.proposed_cost_inr ?? 0).toLocaleString("en-IN")}
                    </div>
                  </div>
                  <div className="rounded-xl border border-border/70 bg-background/70 p-3">
                    <div className="text-xs text-muted-foreground">Cost & Time Impact</div>
                    <div className="text-sm font-semibold">
                      {opt.estimated_cost_delta_inr >= 0 ? "+" : "-"}₹
                      {Math.abs(opt.estimated_cost_delta_inr).toLocaleString("en-IN")} •{" "}
                      {opt.estimated_time_delta_minutes >= 0 ? "+" : ""}
                      {opt.estimated_time_delta_minutes} min transit
                    </div>
                  </div>
                </div>

                {/* Item-Level Diff Table */}
                <div className="space-y-2">
                  <div className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Original vs. Revised Schedule Changes ({diff.changes?.length ?? 0})
                  </div>
                  <div className="space-y-2">
                    {(diff.changes ?? []).map((ch, idx) => (
                      <div
                        key={idx}
                        className="flex flex-col justify-between gap-2 rounded-xl border border-border/70 bg-background/60 px-3.5 py-2.5 text-xs sm:flex-row sm:items-center"
                      >
                        <div className="space-y-0.5">
                          <div className="flex items-center gap-2">
                            <Badge variant={ch.change_type === "removed" ? "warning" : "default"}>
                              {ch.change_type}
                            </Badge>
                            <span className="font-semibold text-foreground">{ch.title}</span>
                          </div>
                          <div className="flex items-center gap-1.5 text-muted-foreground">
                            <span>{ch.original_time}</span>
                            <ArrowRight className="h-3 w-3" />
                            <span className="font-medium text-foreground">{ch.new_time}</span>
                          </div>
                        </div>
                        <span className="font-mono text-xs font-semibold">
                          {ch.cost_delta_inr === 0
                            ? "₹0"
                            : `${ch.cost_delta_inr > 0 ? "+" : "-"}₹${Math.abs(ch.cost_delta_inr).toLocaleString("en-IN")}`}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                {opt.status === "proposed" && opt.approval_id && (
                  <div className="flex flex-wrap gap-3 pt-2">
                    <Button
                      size="sm"
                      onClick={() =>
                        setConfirmTarget({
                          approvalId: opt.approval_id!,
                          decision: "approved",
                          title: opt.title,
                        })
                      }
                    >
                      <CheckCircle2 className="h-4 w-4" /> Approve Option
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        setConfirmTarget({
                          approvalId: opt.approval_id!,
                          decision: "rejected",
                          title: opt.title,
                        })
                      }
                    >
                      <XCircle className="h-4 w-4" /> Reject Option
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
