import { CalendarDays, History as HistoryIcon, Layers, Plane } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTrip } from "@/context/TripContext";

export function HistoryPage() {
  const navigate = useNavigate();
  const { trips, setActiveTripId, isLoading } = useTrip();

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Trip History</h1>
          <p className="text-sm text-muted-foreground">
            Browse all saved trips and preserved itinerary versions.
          </p>
        </div>
        <Link to="/trips/new">
          <Button>
            <Plane className="h-4 w-4" /> Plan New Trip
          </Button>
        </Link>
      </div>

      {isLoading ? (
        <p className="text-sm text-muted-foreground">Loading trip history...</p>
      ) : trips.length === 0 ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <HistoryIcon className="h-4 w-4 text-primary" /> No Trips Recorded
            </CardTitle>
            <CardDescription>
              Create your first trip to see versioned itineraries and history here.
            </CardDescription>
          </CardHeader>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {trips.map((trip) => (
            <Card key={trip.id} className="flex flex-col justify-between">
              <CardHeader>
                <div className="mb-2 flex flex-wrap items-center gap-2">
                  <Badge variant="default">{trip.status}</Badge>
                  <Badge variant="muted">
                    <Layers className="h-3 w-3" /> {trip.version_count} version(s)
                  </Badge>
                  {trip.is_synthetic && <Badge variant="warning">Synthetic</Badge>}
                </div>
                <CardTitle className="text-lg">{trip.title}</CardTitle>
                <CardDescription>
                  {trip.destination_name} • {trip.start_date} to {trip.end_date} ({trip.duration_days}{" "}
                  days, {trip.traveller_count} traveller)
                </CardDescription>
              </CardHeader>
              <CardContent className="flex items-center justify-between gap-3 pt-0">
                <div className="text-sm">
                  <span className="font-semibold text-foreground">
                    ₹{trip.total_estimated_cost_inr.toLocaleString("en-IN")}
                  </span>{" "}
                  <span className="text-xs text-muted-foreground">
                    / ₹{trip.budget_limit_inr.toLocaleString("en-IN")} budget
                  </span>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setActiveTripId(trip.id);
                    navigate("/itinerary");
                  }}
                >
                  <CalendarDays className="h-4 w-4" /> Open Itinerary
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
