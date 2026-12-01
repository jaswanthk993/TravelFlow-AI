import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Compass, Sparkles, UserCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTraveller } from "@/context/TravellerContext";
import {
  loadDemoTraveller,
  submitOnboarding,
  type OnboardingResponse,
} from "@/lib/api";

const INTEREST_OPTIONS = [
  { id: "technology", label: "Technology" },
  { id: "sightseeing", label: "Sightseeing" },
  { id: "food", label: "Food & Culinary" },
  { id: "shopping", label: "Shopping" },
  { id: "culture", label: "Culture & Heritage" },
  { id: "nature", label: "Waterfront & Nature" },
];

export function OnboardingPage() {
  const queryClient = useQueryClient();
  const { registerActiveTraveller } = useTraveller();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [homeCity, setHomeCity] = useState("Bengaluru");
  const [budgetLimit, setBudgetLimit] = useState("60000");
  const [transportMode, setTransportMode] = useState("metro_and_taxi");
  const [travelPace, setTravelPace] = useState("balanced");
  const [interests, setInterests] = useState<string[]>([
    "technology",
    "sightseeing",
    "food",
    "shopping",
  ]);
  const [travelNotes, setTravelNotes] = useState("");
  const [completedResult, setCompletedResult] = useState<OnboardingResponse | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const onSuccess = (data: OnboardingResponse) => {
    setCompletedResult(data);
    setFormError(null);
    registerActiveTraveller(data.profile);
    void queryClient.invalidateQueries({ queryKey: ["travellers"] });
    void queryClient.invalidateQueries({ queryKey: ["preferences", data.profile.id] });
    void queryClient.invalidateQueries({ queryKey: ["system-status"] });
  };

  const onboardingMutation = useMutation({
    mutationFn: submitOnboarding,
    onSuccess,
    onError: (err: Error) => setFormError(err.message),
  });

  const demoMutation = useMutation({
    mutationFn: loadDemoTraveller,
    onSuccess,
    onError: (err: Error) => setFormError(err.message),
  });

  const toggleInterest = (id: string) => {
    setInterests((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    const parsedBudget = Number(budgetLimit);
    if (!fullName.trim() || !email.trim()) {
      setFormError("Please enter both your full name and email address.");
      return;
    }
    if (!Number.isFinite(parsedBudget) || parsedBudget <= 0) {
      setFormError("Please enter a valid positive INR budget.");
      return;
    }

    onboardingMutation.mutate({
      full_name: fullName.trim(),
      email: email.trim(),
      home_city: homeCity.trim() || undefined,
      preferred_currency: "INR",
      interests,
      budget_limit_inr: parsedBudget,
      transport_mode: transportMode,
      travel_pace: travelPace,
      travel_notes: travelNotes.trim() || undefined,
    });
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <section className="flex flex-col justify-between gap-4 rounded-3xl border border-border/80 bg-gradient-to-br from-primary/10 via-card to-secondary/50 p-6 sm:flex-row sm:items-center">
        <div className="space-y-1.5">
          <Badge variant="default">
            <Compass className="h-3.5 w-3.5" /> Personal Preference Agent
          </Badge>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            Traveller Onboarding
          </h1>
          <p className="text-sm text-muted-foreground">
            Set up your travel profile and core preferences. Explicit choices and agent-inferred
            cues are always stored separately.
          </p>
        </div>
        <Button
          type="button"
          variant="secondary"
          onClick={() => demoMutation.mutate()}
          disabled={demoMutation.isPending}
        >
          <Sparkles className="h-4 w-4 text-primary" />
          {demoMutation.isPending ? "Loading Demo..." : "Load Dubai Demo Traveller"}
        </Button>
      </section>

      {formError && (
        <div
          role="alert"
          className="rounded-xl border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive"
        >
          {formError}
        </div>
      )}

      {completedResult && (
        <Card className="border-emerald-200 bg-emerald-50/60">
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2 text-emerald-800">
              <CheckCircle2 className="h-5 w-5" />
              <CardTitle className="text-base">
                Profile Saved for {completedResult.profile.full_name}
              </CardTitle>
            </div>
            <CardDescription className="text-emerald-900/80">
              {completedResult.profile.explicit_preference_count} explicit preferences and{" "}
              {completedResult.profile.inferred_preference_count} inferred cues recorded by{" "}
              {completedResult.agent_response.agent_name}.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-3">
            <Link to="/preferences">
              <Button size="sm">Review & Edit Preferences</Button>
            </Link>
            <Link to="/profile">
              <Button size="sm" variant="outline">
                <UserCheck className="h-4 w-4" /> View Traveller Profile
              </Button>
            </Link>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Create Your Traveller Profile</CardTitle>
          <CardDescription>
            Tell TravelFlow AI how you like to travel. You can edit or remove any preference later.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor="onb-name" className="text-sm font-medium text-foreground">
                  Full Name
                </label>
                <input
                  id="onb-name"
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="e.g., Aarav Mehta"
                  className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                  required
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="onb-email" className="text-sm font-medium text-foreground">
                  Email Address
                </label>
                <input
                  id="onb-email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="e.g., aarav@example.com"
                  className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                  required
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="onb-city" className="text-sm font-medium text-foreground">
                  Home City
                </label>
                <input
                  id="onb-city"
                  type="text"
                  value={homeCity}
                  onChange={(e) => setHomeCity(e.target.value)}
                  placeholder="e.g., Bengaluru"
                  className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="onb-budget" className="text-sm font-medium text-foreground">
                  Typical Trip Budget (₹ INR)
                </label>
                <input
                  id="onb-budget"
                  type="number"
                  min={1000}
                  step={500}
                  value={budgetLimit}
                  onChange={(e) => setBudgetLimit(e.target.value)}
                  className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                  required
                />
              </div>
            </div>

            <div className="space-y-2">
              <span className="text-sm font-medium text-foreground">Travel Interests</span>
              <div className="flex flex-wrap gap-2">
                {INTEREST_OPTIONS.map((opt) => {
                  const selected = interests.includes(opt.id);
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => toggleInterest(opt.id)}
                      className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition-colors ${
                        selected
                          ? "border-primary bg-primary text-primary-foreground"
                          : "border-border bg-card text-muted-foreground hover:bg-muted"
                      }`}
                    >
                      {opt.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor="onb-transport" className="text-sm font-medium text-foreground">
                  Preferred Transport Mode
                </label>
                <select
                  id="onb-transport"
                  value={transportMode}
                  onChange={(e) => setTransportMode(e.target.value)}
                  className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="metro_and_taxi">Metro & Taxi Blend</option>
                  <option value="metro_and_walking">Metro & Walking</option>
                  <option value="private_cab">Private Cab / Ride-Hailing</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="onb-pace" className="text-sm font-medium text-foreground">
                  Daily Itinerary Pace
                </label>
                <select
                  id="onb-pace"
                  value={travelPace}
                  onChange={(e) => setTravelPace(e.target.value)}
                  className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="relaxed">Relaxed (2-3 stops/day)</option>
                  <option value="balanced">Balanced (3-4 stops/day)</option>
                  <option value="packed">Active (4-5 stops/day)</option>
                </select>
              </div>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="onb-notes" className="text-sm font-medium text-foreground">
                Optional Travel Notes (Agent Preference Inference)
              </label>
              <textarea
                id="onb-notes"
                rows={3}
                value={travelNotes}
                onChange={(e) => setTravelNotes(e.target.value)}
                placeholder="e.g., I prefer indoor air-conditioned places during midday heat and taking the metro."
                className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
              />
              <p className="text-xs text-muted-foreground">
                Any cues extracted from your notes are clearly marked as <strong>inferred</strong>{" "}
                and never overwrite your explicit selections.
              </p>
            </div>

            <div className="flex justify-end">
              <Button type="submit" disabled={onboardingMutation.isPending}>
                {onboardingMutation.isPending ? "Saving Profile..." : "Save Profile & Preferences"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
