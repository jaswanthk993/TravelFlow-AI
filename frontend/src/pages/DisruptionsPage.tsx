import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  FileUp,
  GitCompare,
  Plane,
  Radio,
  ShieldAlert,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTrip } from "@/context/TripContext";
import {
  listTripDisruptions,
  simulateFlightDisruption,
  submitManualDisruption,
  uploadCancellationNotice,
  type DisruptionReportResponse,
} from "@/lib/api";

function sourceLabelBadge(sourceKind: string, isSynthetic: boolean) {
  if (sourceKind === "synthetic" || isSynthetic) {
    return <Badge variant="warning">Simulated Synthetic Data</Badge>;
  }
  if (sourceKind === "uploaded_document") {
    return <Badge variant="default">Uploaded Notice</Badge>;
  }
  if (sourceKind === "manual_input") {
    return <Badge variant="muted">Manual User Entry</Badge>;
  }
  return <Badge variant="success">Verified Live</Badge>;
}

export function DisruptionsPage() {
  const queryClient = useQueryClient();
  const { trips, activeTripId, setActiveTripId } = useTrip();

  const [manTitle, setManTitle] = useState("");
  const [manDesc, setManDesc] = useState("");
  const [manDay, setManDay] = useState("2");
  const [manType, setManType] = useState<"weather" | "venue_closure" | "flight_status" | "manual_alert">("venue_closure");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const disruptionsQuery = useQuery({
    queryKey: ["trip-disruptions", activeTripId],
    queryFn: () => listTripDisruptions(activeTripId!),
    enabled: Boolean(activeTripId),
  });

  const onDisruptionRecorded = (resp: DisruptionReportResponse) => {
    setFeedback({
      type: "ok",
      text: `${resp.disruption_case.travel_event.title}: ${resp.disruption_case.affected_items.length} itinerary item(s) affected. Original itinerary remains unchanged.`,
    });
    void queryClient.invalidateQueries({ queryKey: ["trip-disruptions", activeTripId] });
    void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    void queryClient.invalidateQueries({ queryKey: ["trips"] });
  };

  const simMutation = useMutation({
    mutationFn: (status: "cancelled" | "delayed") =>
      simulateFlightDisruption(activeTripId!, {
        flight_ref: "SYN-EK501",
        status,
        delay_minutes: status === "cancelled" ? 360 : 240,
        reason:
          status === "cancelled"
            ? "Simulated outbound flight SYN-EK501 cancellation for recovery demo (Synthetic)."
            : "Simulated 4-hour operational delay on SYN-EK501 (Synthetic).",
      }),
    onSuccess: onDisruptionRecorded,
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  const manualMutation = useMutation({
    mutationFn: () =>
      submitManualDisruption(activeTripId!, {
        event_type: manType,
        title: manTitle.trim(),
        description: manDesc.trim(),
        status: "cancelled",
        day_number: Number(manDay) || 1,
        severity: "high",
      }),
    onSuccess: (resp) => {
      setManTitle("");
      setManDesc("");
      onDisruptionRecorded(resp);
    },
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  const uploadMutation = useMutation({
    mutationFn: (file: File) => uploadCancellationNotice(activeTripId!, file),
    onSuccess: (resp) => {
      setSelectedFile(null);
      onDisruptionRecorded(resp);
    },
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  if (!activeTripId || trips.length === 0) {
    return (
      <Card className="mx-auto max-w-2xl">
        <CardHeader>
          <CardTitle>No Active Trip to Monitor</CardTitle>
          <CardDescription>
            Create a trip first to simulate flight disruptions, report manual alerts, or upload
            cancellation notices.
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

  const handleManualSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!manTitle.trim() || !manDesc.trim()) {
      setFeedback({ type: "err", text: "Provide both a disruption title and description." });
      return;
    }
    manualMutation.mutate();
  };

  const handleUploadSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setFeedback({ type: "err", text: "Select a .txt or .json cancellation notice file first." });
      return;
    }
    uploadMutation.mutate(selectedFile);
  };

  const cases = disruptionsQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-foreground">
              Disruption Management
            </h1>
            <Badge variant="default">Agent 4 • Impact Detection</Badge>
          </div>
          <p className="text-sm text-muted-foreground">
            Simulate synthetic flight status changes, enter manual alerts, or upload cancellation
            notices. Simulated data is always clearly distinguished from live feeds.
          </p>
        </div>

        {trips.length > 1 && (
          <select
            aria-label="Select trip for disruptions"
            value={activeTripId}
            onChange={(e) => setActiveTripId(e.target.value)}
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
              ? "border-amber-300 bg-amber-50 text-amber-950"
              : "border-destructive/40 bg-destructive/10 text-destructive"
          }`}
        >
          {feedback.text}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Synthetic Flight Simulator */}
        <Card>
          <CardHeader>
            <div className="mb-1 flex items-center justify-between">
              <Badge variant="warning">Synthetic Simulator</Badge>
              <Radio className="h-4 w-4 text-amber-700" />
            </div>
            <CardTitle className="text-base">Simulate Flight Status</CardTitle>
            <CardDescription>
              Test how arrival flight SYN-EK501 disruption impacts Day 1 activities (not live
              airline data).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2.5">
            <Button
              className="w-full"
              onClick={() => simMutation.mutate("cancelled")}
              disabled={simMutation.isPending}
            >
              <AlertTriangle className="h-4 w-4" />
              Simulate SYN-EK501 Cancellation
            </Button>
            <Button
              className="w-full"
              variant="outline"
              onClick={() => simMutation.mutate("delayed")}
              disabled={simMutation.isPending}
            >
              Simulate 4h Flight Delay
            </Button>
          </CardContent>
        </Card>

        {/* Manual Disruption Form */}
        <Card>
          <CardHeader>
            <div className="mb-1 flex items-center justify-between">
              <Badge variant="muted">Manual Input</Badge>
              <ShieldAlert className="h-4 w-4 text-primary" />
            </div>
            <CardTitle className="text-base">Report Manual Disruption</CardTitle>
            <CardDescription>
              Log venue closures, weather advisories, or transport outages.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleManualSubmit} className="space-y-2.5">
              <div className="grid grid-cols-2 gap-2">
                <select
                  aria-label="Disruption category"
                  value={manType}
                  onChange={(e) => setManType(e.target.value as typeof manType)}
                  className="rounded-xl border border-input bg-background px-2.5 py-1.5 text-xs"
                >
                  <option value="venue_closure">Venue Closure</option>
                  <option value="weather">Weather Alert</option>
                  <option value="flight_status">Flight Change</option>
                  <option value="manual_alert">Other Alert</option>
                </select>
                <input
                  type="number"
                  min={1}
                  max={14}
                  aria-label="Affected day"
                  value={manDay}
                  onChange={(e) => setManDay(e.target.value)}
                  placeholder="Day #"
                  className="rounded-xl border border-input bg-background px-2.5 py-1.5 text-xs"
                />
              </div>
              <input
                type="text"
                aria-label="Disruption title"
                value={manTitle}
                onChange={(e) => setManTitle(e.target.value)}
                placeholder="e.g., Museum maintenance closure"
                className="w-full rounded-xl border border-input bg-background px-3 py-1.5 text-xs"
                required
              />
              <textarea
                rows={2}
                aria-label="Disruption details"
                value={manDesc}
                onChange={(e) => setManDesc(e.target.value)}
                placeholder="Describe impact or time window..."
                className="w-full rounded-xl border border-input bg-background px-3 py-1.5 text-xs"
                required
              />
              <Button size="sm" type="submit" variant="secondary" disabled={manualMutation.isPending}>
                Log Manual Disruption
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Upload Notice */}
        <Card>
          <CardHeader>
            <div className="mb-1 flex items-center justify-between">
              <Badge variant="default">Document Upload</Badge>
              <FileUp className="h-4 w-4 text-primary" />
            </div>
            <CardTitle className="text-base">Upload Cancellation Notice</CardTitle>
            <CardDescription>
              Upload a UTF-8 `.txt` or `.json` airline/venue notice to extract affected itinerary
              items.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleUploadSubmit} className="space-y-3">
              <input
                type="file"
                accept=".txt,.json,text/plain,application/json"
                aria-label="Upload cancellation notice file"
                onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
                className="block w-full text-xs text-muted-foreground file:mr-3 file:rounded-lg file:border-0 file:bg-secondary file:px-3 file:py-1.5 file:text-xs file:font-medium"
              />
              <Button size="sm" type="submit" variant="outline" disabled={uploadMutation.isPending}>
                <FileUp className="h-4 w-4" />
                {uploadMutation.isPending ? "Parsing Notice..." : "Upload & Analyse Notice"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      {/* Detected Disruption Cases */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-base">Detected Disruption Cases ({cases.length})</CardTitle>
              <CardDescription>
                Shows impacted itinerary items while keeping your confirmed master itinerary intact.
              </CardDescription>
            </div>
            {cases.length > 0 && (
              <Link to="/replanning">
                <Button size="sm" variant="outline">
                  <GitCompare className="h-4 w-4" /> Open Itinerary Replanning
                </Button>
              </Link>
            )}
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {cases.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No disruptions detected for this trip. Use the simulator or forms above to test
              disruption recovery.
            </p>
          ) : (
            cases.map((c) => (
              <div
                key={c.id}
                className="space-y-3 rounded-2xl border border-amber-200 bg-amber-50/40 p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="warning">{c.severity}</Badge>
                    {sourceLabelBadge(c.travel_event.source_kind, c.travel_event.is_synthetic)}
                    <Badge variant="muted">{c.status}</Badge>
                  </div>
                  {c.travel_event.provider_ref && (
                    <span className="font-mono text-xs text-muted-foreground">
                      Ref: {c.travel_event.provider_ref}
                    </span>
                  )}
                </div>

                <div>
                  <h4 className="text-sm font-semibold text-foreground">{c.travel_event.title}</h4>
                  <p className="mt-1 text-xs text-muted-foreground">{c.summary}</p>
                </div>

                <div className="space-y-1.5">
                  <div className="text-xs font-semibold text-foreground">
                    Affected Itinerary Activities ({c.affected_items.length}):
                  </div>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {c.affected_items.map((item) => (
                      <div
                        key={item.item_id}
                        className="rounded-xl border border-border/80 bg-card px-3 py-2 text-xs"
                      >
                        <div className="font-medium text-foreground">{item.title}</div>
                        <div className="text-muted-foreground">
                          Day {item.day_number} • {item.start_time}–{item.end_time}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
