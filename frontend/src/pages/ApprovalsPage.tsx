import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTrip } from "@/context/TripContext";
import { decideApproval, listApprovals } from "@/lib/api";

export function ApprovalsPage() {
  const queryClient = useQueryClient();
  const { activeTripId } = useTrip();
  const [noteById, setNoteById] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState<string | null>(null);

  const approvalsQuery = useQuery({
    queryKey: ["approvals", activeTripId ?? "all"],
    queryFn: () => listApprovals(activeTripId ?? undefined),
  });

  const decideMutation = useMutation({
    mutationFn: ({
      id,
      decision,
      note,
    }: {
      id: string;
      decision: "approved" | "rejected";
      note?: string;
    }) => decideApproval(id, decision, note),
    onSuccess: (updated) => {
      setFeedback(`Approval marked '${updated.status}'. Audit history updated.`);
      void queryClient.invalidateQueries({ queryKey: ["approvals"] });
      void queryClient.invalidateQueries({ queryKey: ["recovery-options"] });
      void queryClient.invalidateQueries({ queryKey: ["trip-detail"] });
      void queryClient.invalidateQueries({ queryKey: ["trips"] });
    },
    onError: (err: Error) => setFeedback(err.message),
  });

  const approvals = approvalsQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">Approval Management</h1>
        <p className="text-sm text-muted-foreground">
          Review, approve, or reject consequential itinerary updates proposed by TravelFlow AI
          agents.
        </p>
      </div>

      {feedback && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          {feedback}
        </div>
      )}

      {approvals.length === 0 ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">No Approval Requests</CardTitle>
            <CardDescription>
              When the Itinerary Replanning Agent proposes schedule changes, approval requests will
              appear here.
            </CardDescription>
          </CardHeader>
        </Card>
      ) : (
        <div className="space-y-4">
          {approvals.map((app) => (
            <Card key={app.id}>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge
                      variant={
                        app.status === "approved"
                          ? "success"
                          : app.status === "pending"
                          ? "warning"
                          : "muted"
                      }
                    >
                      {app.status}
                    </Badge>
                    <Badge variant="muted">{app.action_type}</Badge>
                    <span className="font-mono text-xs text-muted-foreground">
                      by {app.requested_by_agent}
                    </span>
                  </div>
                </div>
                <CardTitle className="text-base">{app.title}</CardTitle>
                <CardDescription>{app.description}</CardDescription>
              </CardHeader>

              <CardContent className="space-y-3">
                {app.decision_note && (
                  <p className="text-xs text-muted-foreground">Decision note: {app.decision_note}</p>
                )}

                {app.status === "pending" && (
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                    <input
                      type="text"
                      aria-label={`Decision note for ${app.title}`}
                      value={noteById[app.id] ?? ""}
                      onChange={(e) =>
                        setNoteById((prev) => ({ ...prev, [app.id]: e.target.value }))
                      }
                      placeholder="Optional approval/rejection note"
                      className="flex-1 rounded-xl border border-input bg-background px-3 py-1.5 text-sm"
                    />
                    <div className="flex gap-2">
                      <Button
                        size="sm"
                        onClick={() =>
                          decideMutation.mutate({
                            id: app.id,
                            decision: "approved",
                            note: noteById[app.id],
                          })
                        }
                        disabled={decideMutation.isPending}
                      >
                        <CheckCircle2 className="h-4 w-4" /> Approve
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          decideMutation.mutate({
                            id: app.id,
                            decision: "rejected",
                            note: noteById[app.id],
                          })
                        }
                        disabled={decideMutation.isPending}
                      >
                        <XCircle className="h-4 w-4" /> Reject
                      </Button>
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
