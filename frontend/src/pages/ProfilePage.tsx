import { useEffect, useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Compass, SlidersHorizontal, UserRound } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTraveller } from "@/context/TravellerContext";
import { updateTraveller } from "@/lib/api";

export function ProfilePage() {
  const queryClient = useQueryClient();
  const { travellers, activeTraveller, setActiveTravellerId, isLoading } = useTraveller();

  const [fullName, setFullName] = useState("");
  const [homeCity, setHomeCity] = useState("");
  const [currency, setCurrency] = useState("INR");
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (activeTraveller) {
      setFullName(activeTraveller.full_name);
      setHomeCity(activeTraveller.home_city ?? "");
      setCurrency(activeTraveller.preferred_currency);
    }
  }, [activeTraveller]);

  const updateMutation = useMutation({
    mutationFn: (payload: { full_name: string; home_city: string; preferred_currency: string }) =>
      updateTraveller(activeTraveller!.id, payload),
    onSuccess: (updated) => {
      setSavedNotice(`Updated profile for ${updated.full_name}.`);
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["travellers"] });
    },
    onError: (err: Error) => {
      setErrorMsg(err.message);
      setSavedNotice(null);
    },
  });

  if (isLoading) {
    return <div className="text-sm text-muted-foreground">Loading traveller profile...</div>;
  }

  if (!activeTraveller) {
    return (
      <Card className="mx-auto max-w-2xl">
        <CardHeader>
          <CardTitle>No Traveller Profile Yet</CardTitle>
          <CardDescription>
            Start onboarding to create your personal traveller profile or load the synthetic Dubai
            demo traveller.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Link to="/onboarding">
            <Button>
              <Compass className="h-4 w-4" /> Go to Onboarding
            </Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!fullName.trim()) {
      setErrorMsg("Full name cannot be blank.");
      return;
    }
    updateMutation.mutate({
      full_name: fullName.trim(),
      home_city: homeCity.trim(),
      preferred_currency: currency,
    });
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Traveller Profile</h1>
          <p className="text-sm text-muted-foreground">
            Manage personal traveller details and switch between active profiles.
          </p>
        </div>
        {travellers.length > 1 && (
          <div className="flex items-center gap-2">
            <label htmlFor="profile-switcher" className="text-xs font-medium text-muted-foreground">
              Active Traveller:
            </label>
            <select
              id="profile-switcher"
              value={activeTraveller.id}
              onChange={(e) => {
                setSavedNotice(null);
                setActiveTravellerId(e.target.value);
              }}
              className="rounded-xl border border-input bg-card px-3 py-1.5 text-sm"
            >
              {travellers.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.full_name} ({t.email})
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Traveller</CardDescription>
            <CardTitle className="flex items-center gap-2 text-lg">
              <UserRound className="h-4 w-4 text-primary" />
              {activeTraveller.full_name}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">{activeTraveller.email}</CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Explicit Preferences</CardDescription>
            <CardTitle className="text-2xl">{activeTraveller.explicit_preference_count}</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Directly confirmed by you
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Inferred Preferences</CardDescription>
            <CardTitle className="text-2xl">{activeTraveller.inferred_preference_count}</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Suggested from your travel notes
          </CardContent>
        </Card>
      </div>

      {savedNotice && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          <CheckCircle2 className="h-4 w-4" />
          {savedNotice}
        </div>
      )}

      {errorMsg && (
        <div className="rounded-xl border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive">
          {errorMsg}
        </div>
      )}

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>Profile Details</CardTitle>
              <CardDescription>Changes are logged in the audit trail.</CardDescription>
            </div>
            <Badge variant="success">Active</Badge>
          </div>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor="prof-name" className="text-sm font-medium">
                  Full Name
                </label>
                <input
                  id="prof-name"
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                  required
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="prof-city" className="text-sm font-medium">
                  Home City
                </label>
                <input
                  id="prof-city"
                  type="text"
                  value={homeCity}
                  onChange={(e) => setHomeCity(e.target.value)}
                  className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="prof-currency" className="text-sm font-medium">
                  Preferred Currency
                </label>
                <select
                  id="prof-currency"
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value)}
                  className="w-full rounded-xl border border-input bg-background px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                >
                  <option value="INR">INR (₹)</option>
                  <option value="AED">AED</option>
                  <option value="USD">USD ($)</option>
                </select>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
              <Link to="/preferences">
                <Button type="button" variant="outline">
                  <SlidersHorizontal className="h-4 w-4" />
                  Manage Preferences
                </Button>
              </Link>
              <Button type="submit" disabled={updateMutation.isPending}>
                {updateMutation.isPending ? "Saving..." : "Save Profile Changes"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
