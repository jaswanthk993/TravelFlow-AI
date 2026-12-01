import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarDays, CheckCircle2, Compass, Plane, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTraveller } from "@/context/TravellerContext";
import { useTrip } from "@/context/TripContext";
import {
  createDemoDubaiTrip,
  createTrip,
  listDestinations,
  type TripGenerationResponse,
} from "@/lib/api";

function defaultStartDate(): string {
  const d = new Date();
  d.setDate(d.getDate() + 14);
  return d.toISOString().slice(0, 10);
}

export function TripCreatePage() {
  const queryClient = useQueryClient();
  const { activeTraveller, refetchTravellers } = useTraveller();
  const { registerActiveTrip } = useTrip();

  const destQuery = useQuery({
    queryKey: ["destinations"],
    queryFn: listDestinations,
  });

  const [title, setTitle] = useState("Dubai 5-Day Tech & City Escape");
  const [destinationId, setDestinationId] = useState("dest-dubai-synthetic");
  const [startDate, setStartDate] = useState(defaultStartDate);
  const [durationDays, setDurationDays] = useState("5");
  const [travellerCount, setTravellerCount] = useState("1");
  const [budgetInr, setBudgetInr] = useState("60000");
  const [notes, setNotes] = useState("");
  const [generated, setGenerated] = useState<TripGenerationResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSuccess = (resp: TripGenerationResponse) => {
    setGenerated(resp);
    setErrorMsg(null);
    registerActiveTrip(resp.detail.trip);
    refetchTravellers();
    void queryClient.invalidateQueries({ queryKey: ["trips"] });
    void queryClient.invalidateQueries({ queryKey: ["system-status"] });
  };

  const createMutation = useMutation({
    mutationFn: createTrip,
    onSuccess: handleSuccess,
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const demoMutation = useMutation({
    mutationFn: () => createDemoDubaiTrip(activeTraveller?.id),
    onSuccess: handleSuccess,
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!activeTraveller) {
      setErrorMsg("Please complete onboarding or use the one-click Dubai Demo Trip button.");
      return;
    }
    const days = Number(durationDays);
    const count = Number(travellerCount);
    const budget = Number(budgetInr);
    if (!Number.isInteger(days) || days < 1 || days > 14) {
      setErrorMsg("Duration must be between 1 and 14 days.");
      return;
    }
    if (!Number.isFinite(budget) || budget <= 0) {
      setErrorMsg("Budget must be a positive INR amount.");
      return;
    }
    createMutation.mutate({
      user_id: activeTraveller.id,
      destination_id: destinationId,
      title: title.trim(),
      start_date: startDate,
      duration_days: days,
      traveller_count: count,
      budget_limit_inr: budget,
      notes: notes.trim() || undefined,
    });
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <section className="flex flex-col justify-between gap-4 rounded-3xl border border-border/80 bg-gradient-to-br from-primary/10 via-card to-secondary/50 p-6 sm:flex-row sm:items-center">
        <div className="space-y-1.5">
          <Badge variant="default">
            <Plane className="h-3.5 w-3.5" /> Trip Planning Agent (NetworkX + OR-Tools)
          </Badge>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Plan a New Trip</h1>
          <p className="text-sm text-muted-foreground">
            Generate a conflict-free multi-day itinerary tailored to your preferences, opening
            hours, transit times, and INR budget.
          </p>
        </div>
        <Button
          type="button"
          variant="secondary"
          onClick={() => demoMutation.mutate()}
          disabled={demoMutation.isPending}
        >
          <Sparkles className="h-4 w-4 text-primary" />
          {demoMutation.isPending ? "Generating Demo..." : "Generate 5-Day Dubai Demo Trip"}
        </Button>
      </section>

      {errorMsg && (
        <div
          role="alert"
          className="rounded-xl border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive"
        >
          {errorMsg}
        </div>
      )}

      {generated && (
        <Card className="border-emerald-200 bg-emerald-50/70">
          <CardHeader className="pb-3">
            <div className="flex flex-wrap items-center gap-2">
              <CheckCircle2 className="h-5 w-5 text-emerald-700" />
              <CardTitle className="text-base text-emerald-950">
                Itinerary Ready: {generated.detail.trip.title}
              </CardTitle>
              <Badge variant="warning">Synthetic Estimates</Badge>
            </div>
            <CardDescription className="text-emerald-900/80">
              Created version v{generated.detail.active_version?.version_number ?? 1} across{" "}
              {generated.detail.days.length} day(s) • Estimated total: ₹
              {generated.detail.trip.total_estimated_cost_inr.toLocaleString("en-IN")} •{" "}
              {generated.detail.conflicts.length} schedule conflict(s).
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-3">
            <Link to="/itinerary">
              <Button size="sm">
                <CalendarDays className="h-4 w-4" /> Open Full Itinerary
              </Button>
            </Link>
            <Link to="/history">
              <Button size="sm" variant="outline">
                View Trip History
              </Button>
            </Link>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Trip Parameters</CardTitle>
          <CardDescription>
            {activeTraveller
              ? `Planning for ${activeTraveller.full_name} (${activeTraveller.explicit_preference_count} explicit, ${activeTraveller.inferred_preference_count} inferred preferences).`
              : "No active traveller profile selected yet — complete onboarding or click the Dubai Demo Trip button above."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!activeTraveller ? (
            <div className="flex flex-wrap gap-3">
              <Link to="/onboarding">
                <Button variant="outline">
                  <Compass className="h-4 w-4" /> Complete Traveller Onboarding
                </Button>
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-5">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5 sm:col-span-2">
                  <label htmlFor="trip-title" className="text-sm font-medium">
                    Trip Title
                  </label>
                  <input
                    id="trip-title"
                    type="text"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm"
                    required
                  />
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="trip-dest" className="text-sm font-medium">
                    Destination
                  </label>
                  <select
                    id="trip-dest"
                    value={destinationId}
                    onChange={(e) => setDestinationId(e.target.value)}
                    className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm"
                  >
                    {(destQuery.data ?? []).map((dest) => (
                      <option key={dest.id} value={dest.id}>
                        {dest.name}, {dest.country} ({dest.activity_count} activities • Synthetic)
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="trip-start" className="text-sm font-medium">
                    Start Date
                  </label>
                  <input
                    id="trip-start"
                    type="date"
                    value={startDate}
                    onChange={(e) => setStartDate(e.target.value)}
                    className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm"
                    required
                  />
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="trip-days" className="text-sm font-medium">
                    Duration (Days)
                  </label>
                  <input
                    id="trip-days"
                    type="number"
                    min={1}
                    max={14}
                    value={durationDays}
                    onChange={(e) => setDurationDays(e.target.value)}
                    className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm"
                    required
                  />
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="trip-budget" className="text-sm font-medium">
                    Total Budget (₹ INR)
                  </label>
                  <input
                    id="trip-budget"
                    type="number"
                    min={5000}
                    step={500}
                    value={budgetInr}
                    onChange={(e) => setBudgetInr(e.target.value)}
                    className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm"
                    required
                  />
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="trip-count" className="text-sm font-medium">
                    Number of Travellers
                  </label>
                  <input
                    id="trip-count"
                    type="number"
                    min={1}
                    max={12}
                    value={travellerCount}
                    onChange={(e) => setTravellerCount(e.target.value)}
                    className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm"
                    required
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="trip-notes" className="text-sm font-medium">
                  Trip Notes (Optional)
                </label>
                <textarea
                  id="trip-notes"
                  rows={2}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="e.g., Focus on futuristic technology museums, skyline views, and local food."
                  className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm"
                />
              </div>

              <div className="flex items-center justify-between gap-4 pt-2">
                <p className="text-xs text-muted-foreground">
                  Plans are saved as unbooked synthetic itineraries — no external bookings are
                  triggered.
                </p>
                <Button type="submit" disabled={createMutation.isPending}>
                  {createMutation.isPending ? "Optimizing Itinerary..." : "Create Trip & Plan"}
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
