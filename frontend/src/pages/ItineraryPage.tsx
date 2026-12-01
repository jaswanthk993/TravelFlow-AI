import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Layers,
  MapPin,
  Pencil,
  Plane,
  Plus,
  RefreshCw,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTrip } from "@/context/TripContext";
import {
  addItineraryItem,
  getTripDetail,
  regenerateItinerary,
  updateItineraryItem,
  type ItineraryItem,
} from "@/lib/api";

export function ItineraryPage() {
  const queryClient = useQueryClient();
  const { trips, activeTripId, setActiveTripId } = useTrip();

  const [selectedVersionId, setSelectedVersionId] = useState<string | undefined>(undefined);
  const [editingItem, setEditingItem] = useState<ItineraryItem | null>(null);
  const [editStart, setEditStart] = useState("");
  const [editEnd, setEditEnd] = useState("");

  const [addDay, setAddDay] = useState("2");
  const [addTitle, setAddTitle] = useState("");
  const [addStart, setAddStart] = useState("13:00");
  const [addEnd, setAddEnd] = useState("14:30");
  const [addCost, setAddCost] = useState("800");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const detailQuery = useQuery({
    queryKey: ["trip-detail", activeTripId, selectedVersionId ?? "active"],
    queryFn: () => getTripDetail(activeTripId!, selectedVersionId),
    enabled: Boolean(activeTripId),
  });

  const refreshTrip = () => {
    void queryClient.invalidateQueries({ queryKey: ["trip-detail", activeTripId] });
    void queryClient.invalidateQueries({ queryKey: ["trips"] });
  };

  const regenMutation = useMutation({
    mutationFn: () => regenerateItinerary(activeTripId!),
    onSuccess: (resp) => {
      setSelectedVersionId(undefined);
      setFeedback({
        type: "ok",
        text: `Generated new itinerary version v${resp.detail.active_version?.version_number}. Previous versions remain preserved.`,
      });
      refreshTrip();
    },
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  const updateItemMutation = useMutation({
    mutationFn: ({ itemId, start_time, end_time }: { itemId: string; start_time: string; end_time: string }) =>
      updateItineraryItem(activeTripId!, itemId, { start_time, end_time }),
    onSuccess: (updatedDetail) => {
      setEditingItem(null);
      setFeedback({
        type: updatedDetail.conflicts.length > 0 ? "err" : "ok",
        text:
          updatedDetail.conflicts.length > 0
            ? `Time updated — ${updatedDetail.conflicts.length} schedule conflict(s) detected.`
            : "Item schedule updated with zero conflicts.",
      });
      refreshTrip();
    },
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  const addItemMutation = useMutation({
    mutationFn: () =>
      addItineraryItem(activeTripId!, {
        day_number: Number(addDay),
        title: addTitle.trim(),
        item_type: "activity",
        start_time: addStart,
        end_time: addEnd,
        estimated_cost_inr: Number(addCost) || 0,
        travel_time_minutes: 15,
        rationale: "Custom stop added from Itinerary Management.",
      }),
    onSuccess: (updatedDetail) => {
      setAddTitle("");
      setFeedback({
        type: updatedDetail.conflicts.length > 0 ? "err" : "ok",
        text:
          updatedDetail.conflicts.length > 0
            ? `Custom activity added — ${updatedDetail.conflicts.length} schedule conflict(s) flagged below.`
            : "Custom activity added cleanly.",
      });
      refreshTrip();
    },
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  if (!activeTripId || trips.length === 0) {
    return (
      <Card className="mx-auto max-w-2xl">
        <CardHeader>
          <CardTitle>No Trips Planned Yet</CardTitle>
          <CardDescription>
            Create a trip or generate the 5-day synthetic Dubai demo itinerary to view timelines and
            conflict checks.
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

  const detail = detailQuery.data;

  const handleAddSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!addTitle.trim()) {
      setFeedback({ type: "err", text: "Enter an activity title." });
      return;
    }
    addItemMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-foreground">
              {detail?.trip.title ?? "Itinerary Management"}
            </h1>
            <Badge variant="warning">Synthetic & Unbooked Plan</Badge>
          </div>
          {detail && (
            <p className="mt-1 text-sm text-muted-foreground">
              {detail.trip.destination_name} • {detail.trip.start_date} to {detail.trip.end_date} (
              {detail.trip.duration_days} days) • Est. ₹
              {detail.trip.total_estimated_cost_inr.toLocaleString("en-IN")} / ₹
              {detail.trip.budget_limit_inr.toLocaleString("en-IN")} •{" "}
              {detail.route_metrics.total_distance_km ?? 0} km total transit
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {trips.length > 1 && (
            <select
              aria-label="Select trip"
              value={activeTripId}
              onChange={(e) => {
                setSelectedVersionId(undefined);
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

          {detail && detail.versions.length > 0 && (
            <select
              aria-label="Select itinerary version"
              value={selectedVersionId ?? detail.active_version?.id ?? ""}
              onChange={(e) => setSelectedVersionId(e.target.value)}
              className="rounded-xl border border-input bg-card px-3 py-2 text-sm"
            >
              {detail.versions.map((v) => (
                <option key={v.id} value={v.id}>
                  v{v.version_number} ({v.status}) — ₹{v.total_estimated_cost_inr.toLocaleString("en-IN")}
                </option>
              ))}
            </select>
          )}

          <Button
            size="sm"
            variant="outline"
            onClick={() => regenMutation.mutate()}
            disabled={regenMutation.isPending}
          >
            <RefreshCw className={`h-4 w-4 ${regenMutation.isPending ? "animate-spin" : ""}`} />
            New Version
          </Button>
        </div>
      </div>

      {feedback && (
        <div
          className={`rounded-xl border px-4 py-3 text-sm ${
            feedback.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-amber-300 bg-amber-50 text-amber-950"
          }`}
        >
          {feedback.text}
        </div>
      )}

      {/* Schedule Conflict Detector Banner */}
      {detail && (
        <Card
          className={
            detail.conflicts.length > 0
              ? "border-amber-300 bg-amber-50/70"
              : "border-emerald-200 bg-emerald-50/50"
          }
        >
          <CardHeader className="py-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                {detail.conflicts.length > 0 ? (
                  <AlertTriangle className="h-5 w-5 text-amber-700" />
                ) : (
                  <CheckCircle2 className="h-5 w-5 text-emerald-700" />
                )}
                <CardTitle className="text-base">
                  {detail.conflicts.length > 0
                    ? `${detail.conflicts.length} Schedule Conflict(s) Detected`
                    : "Schedule Verified: Zero Conflicts"}
                </CardTitle>
              </div>
              <Badge variant={detail.conflicts.length > 0 ? "warning" : "success"}>
                <Layers className="h-3 w-3" /> Version v{detail.active_version?.version_number ?? 1}
              </Badge>
            </div>
            {detail.conflicts.length > 0 && (
              <ul className="mt-2 list-disc space-y-1 pl-6 text-sm text-amber-950">
                {detail.conflicts.map((c, idx) => (
                  <li key={`${c.conflict_type}-${idx}`}>{c.message}</li>
                ))}
              </ul>
            )}
          </CardHeader>
        </Card>
      )}

      {/* Day-by-day Timeline */}
      {detailQuery.isLoading ? (
        <div className="text-sm text-muted-foreground">Loading itinerary timeline...</div>
      ) : (
        <div className="space-y-5">
          {(detail?.days ?? []).map((day) => (
            <Card key={day.id}>
              <CardHeader className="border-b border-border/60 bg-secondary/30 pb-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle className="text-lg">
                      Day {day.day_number}: {day.theme ?? "City Exploration"}
                    </CardTitle>
                    <CardDescription>
                      {day.date} {day.notes ? `• ${day.notes}` : ""}
                    </CardDescription>
                  </div>
                  <Badge variant="muted">{day.items.length} stops</Badge>
                </div>
              </CardHeader>
              <CardContent className="divide-y divide-border/60 pt-2">
                {day.items.map((item) => {
                  const isEditing = editingItem?.id === item.id;
                  return (
                    <div
                      key={item.id}
                      className="flex flex-col justify-between gap-4 py-4 sm:flex-row sm:items-start"
                    >
                      <div className="space-y-1.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="inline-flex items-center gap-1 rounded-lg bg-primary/10 px-2.5 py-1 font-mono text-xs font-semibold text-primary">
                            <Clock className="h-3 w-3" />
                            {item.start_time} – {item.end_time}
                          </span>
                          <Badge variant="muted">{item.category ?? item.item_type}</Badge>
                          {item.is_synthetic && <Badge variant="warning">Synthetic</Badge>}
                          <span className="text-xs text-muted-foreground">
                            {item.booking_status.replace(/_/g, " ")}
                          </span>
                        </div>

                        <div className="text-base font-semibold text-foreground">{item.title}</div>

                        <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
                          {item.place_name && (
                            <span className="inline-flex items-center gap-1">
                              <MapPin className="h-3.5 w-3.5" /> {item.place_name}
                            </span>
                          )}
                          {item.open_time && item.close_time && (
                            <span>
                              Hours: {item.open_time}–{item.close_time}
                            </span>
                          )}
                          {item.travel_time_minutes > 0 && (
                            <span>Transit: ~{item.travel_time_minutes} min</span>
                          )}
                        </div>

                        {item.rationale && (
                          <p className="text-xs leading-relaxed text-muted-foreground">
                            Why: {item.rationale}
                          </p>
                        )}

                        {isEditing && (
                          <div className="mt-2 flex flex-wrap items-center gap-2">
                            <input
                              type="time"
                              aria-label={`Start time for ${item.title}`}
                              value={editStart}
                              onChange={(e) => setEditStart(e.target.value)}
                              className="rounded-lg border border-input bg-background px-2.5 py-1 text-xs"
                            />
                            <input
                              type="time"
                              aria-label={`End time for ${item.title}`}
                              value={editEnd}
                              onChange={(e) => setEditEnd(e.target.value)}
                              className="rounded-lg border border-input bg-background px-2.5 py-1 text-xs"
                            />
                            <Button
                              size="sm"
                              onClick={() =>
                                updateItemMutation.mutate({
                                  itemId: item.id,
                                  start_time: editStart,
                                  end_time: editEnd,
                                })
                              }
                            >
                              Save Time
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => setEditingItem(null)}
                            >
                              Cancel
                            </Button>
                          </div>
                        )}
                      </div>

                      <div className="flex shrink-0 items-center gap-3">
                        <div className="text-right">
                          <div className="text-sm font-semibold text-foreground">
                            ₹{item.estimated_cost_inr.toLocaleString("en-IN")}
                          </div>
                          <div className="text-[11px] text-muted-foreground">est. cost</div>
                        </div>
                        <Button
                          size="sm"
                          variant="outline"
                          aria-label={`Adjust time for ${item.title}`}
                          onClick={() => {
                            setEditingItem(item);
                            setEditStart(item.start_time);
                            setEditEnd(item.end_time);
                          }}
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </div>
                  );
                })}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Add Custom Activity Form */}
      {detail && detail.days.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Add Custom Activity or Stop</CardTitle>
            <CardDescription>
              Add an extra stop to the active version. Overlapping times or budget overruns are
              automatically flagged by the conflict detector.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleAddSubmit} className="grid gap-3 sm:grid-cols-6">
              <div className="space-y-1">
                <label htmlFor="add-day" className="text-xs font-medium">
                  Day
                </label>
                <select
                  id="add-day"
                  value={addDay}
                  onChange={(e) => setAddDay(e.target.value)}
                  className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
                >
                  {detail.days.map((d) => (
                    <option key={d.id} value={d.day_number}>
                      Day {d.day_number}
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-1 sm:col-span-2">
                <label htmlFor="add-title" className="text-xs font-medium">
                  Activity Title
                </label>
                <input
                  id="add-title"
                  type="text"
                  value={addTitle}
                  onChange={(e) => setAddTitle(e.target.value)}
                  placeholder="e.g., Sunset Coffee at Downtown"
                  className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
                  required
                />
              </div>

              <div className="space-y-1">
                <label htmlFor="add-start" className="text-xs font-medium">
                  Start
                </label>
                <input
                  id="add-start"
                  type="time"
                  value={addStart}
                  onChange={(e) => setAddStart(e.target.value)}
                  className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
                />
              </div>

              <div className="space-y-1">
                <label htmlFor="add-end" className="text-xs font-medium">
                  End
                </label>
                <input
                  id="add-end"
                  type="time"
                  value={addEnd}
                  onChange={(e) => setAddEnd(e.target.value)}
                  className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
                />
              </div>

              <div className="space-y-1">
                <label htmlFor="add-cost" className="text-xs font-medium">
                  Est. ₹ Cost
                </label>
                <input
                  id="add-cost"
                  type="number"
                  min={0}
                  value={addCost}
                  onChange={(e) => setAddCost(e.target.value)}
                  className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
                />
              </div>

              <div className="sm:col-span-6">
                <Button type="submit" size="sm" disabled={addItemMutation.isPending}>
                  <Plus className="h-4 w-4" />
                  {addItemMutation.isPending ? "Adding..." : "Add Stop to Itinerary"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
