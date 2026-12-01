import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  BellRing,
  CheckSquare,
  Luggage,
  Plane,
  Sparkles,
  Square,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTrip } from "@/context/TripContext";
import { getTripAssistantBriefing } from "@/lib/api";

export function AssistantPage() {
  const { trips, activeTripId, setActiveTripId } = useTrip();
  const [checkedIds, setCheckedIds] = useState<Record<string, boolean>>({});

  const briefingQuery = useQuery({
    queryKey: ["assistant-briefing", activeTripId],
    queryFn: () => getTripAssistantBriefing(activeTripId!),
    enabled: Boolean(activeTripId),
  });

  if (!activeTripId || trips.length === 0) {
    return (
      <Card className="mx-auto max-w-2xl">
        <CardHeader>
          <CardTitle>No Active Trip for Travel Assistant</CardTitle>
          <CardDescription>
            Create a trip first to get personalized daily schedules, packing lists, checklists, and
            reminders.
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

  const data = briefingQuery.data;

  const toggleCheck = (id: string) => {
    setCheckedIds((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-foreground">
              Personal Travel Assistant
            </h1>
            <Badge variant="default">
              <Sparkles className="h-3 w-3" /> Agent 6
            </Badge>
          </div>
          <p className="text-sm text-muted-foreground">
            Daily briefings, climate-aware packing list, pre-trip checklist, and reminders.
          </p>
        </div>

        {trips.length > 1 && (
          <select
            aria-label="Select trip for assistant"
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

      {briefingQuery.isLoading ? (
        <p className="text-sm text-muted-foreground">Preparing travel briefing...</p>
      ) : (
        data && (
          <>
            <Card className="border-primary/20 bg-gradient-to-br from-primary/5 via-card to-secondary/40">
              <CardHeader>
                <div className="flex flex-wrap items-center gap-2">
                  <CardTitle className="text-lg">{data.trip_title}</CardTitle>
                  {data.is_synthetic && <Badge variant="warning">Synthetic Plan</Badge>}
                </div>
                <CardDescription className="text-sm leading-relaxed text-foreground/90">
                  {data.summary}
                </CardDescription>
              </CardHeader>
            </Card>

            <div className="grid gap-6 lg:grid-cols-2">
              {/* Travel Checklist */}
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <CheckSquare className="h-4 w-4 text-primary" /> Pre-Trip Travel Checklist
                  </CardTitle>
                  <CardDescription>Tap items to mark them ready.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-2.5">
                  {data.checklist.map((item) => {
                    const checked = Boolean(checkedIds[item.id]);
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => toggleCheck(item.id)}
                        className="flex w-full items-start justify-between gap-3 rounded-xl border border-border/80 bg-background/70 p-3 text-left transition-colors hover:bg-muted/60"
                      >
                        <span className="flex items-start gap-2.5 text-sm">
                          {checked ? (
                            <CheckSquare className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
                          ) : (
                            <Square className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
                          )}
                          <span className={checked ? "line-through text-muted-foreground" : ""}>
                            {item.label}
                          </span>
                        </span>
                        <Badge variant={item.priority === "high" ? "warning" : "muted"}>
                          {item.priority}
                        </Badge>
                      </button>
                    );
                  })}
                </CardContent>
              </Card>

              {/* Reminders */}
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <BellRing className="h-4 w-4 text-primary" /> Key Reminders
                  </CardTitle>
                  <CardDescription>Timed around your departure and flight buffers.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  {data.reminders.map((rem, idx) => (
                    <div
                      key={`${rem.title}-${idx}`}
                      className="rounded-xl border border-border/80 bg-secondary/30 p-3.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-foreground">{rem.title}</span>
                        <Badge variant="muted">{rem.when}</Badge>
                      </div>
                      <p className="mt-1 text-xs text-muted-foreground">{rem.detail}</p>
                    </div>
                  ))}
                </CardContent>
              </Card>
            </div>

            {/* Packing List */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Luggage className="h-4 w-4 text-primary" /> Smart Packing List
                </CardTitle>
                <CardDescription>
                  Tailored to {data.destination}, indoor/outdoor stops, and trip duration.
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-4 md:grid-cols-3">
                {data.packing_list.map((group) => (
                  <div
                    key={group.category}
                    className="rounded-2xl border border-border/70 bg-background/60 p-4"
                  >
                    <h4 className="mb-2 text-sm font-semibold text-foreground">{group.category}</h4>
                    <ul className="list-disc space-y-1.5 pl-4 text-xs text-muted-foreground">
                      {group.items.map((item) => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  </div>
                ))}
              </CardContent>
            </Card>

            {/* Daily Schedule Briefings */}
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Daily Schedule Digest</CardTitle>
              </CardHeader>
              <CardContent className="grid gap-4 md:grid-cols-2">
                {data.daily_schedules.map((day) => (
                  <div
                    key={day.day_number}
                    className="rounded-2xl border border-border/80 bg-background/60 p-4"
                  >
                    <div className="mb-2 flex items-center justify-between">
                      <span className="text-sm font-semibold">
                        Day {day.day_number}: {day.theme}
                      </span>
                      <Badge variant="muted">{day.date}</Badge>
                    </div>
                    <div className="space-y-1.5">
                      {day.schedule.map((slot, idx) => (
                        <div key={idx} className="flex justify-between gap-2 text-xs">
                          <span className="font-mono text-primary">{slot.time}</span>
                          <span className="flex-1 truncate text-foreground">{slot.title}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </>
        )
      )}
    </div>
  );
}
