import { ArrowLeft, CalendarClock } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface ModuleRoadmapPageProps {
  title: string;
  phase: number;
  summary: string;
  plannedCapabilities: string[];
}

export function ModuleRoadmapPage({
  title,
  phase,
  summary,
  plannedCapabilities,
}: ModuleRoadmapPageProps) {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Card>
        <CardHeader>
          <div className="mb-2 flex items-center gap-2">
            <Badge variant="muted">
              <CalendarClock className="h-3.5 w-3.5" /> Scheduled for Phase {phase}
            </Badge>
          </div>
          <CardTitle className="text-2xl">{title}</CardTitle>
          <CardDescription className="text-sm leading-relaxed">{summary}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <div>
            <h4 className="mb-2 text-sm font-semibold text-foreground">
              Planned Capabilities in Phase {phase}
            </h4>
            <ul className="list-disc space-y-1.5 pl-5 text-sm text-muted-foreground">
              {plannedCapabilities.map((cap) => (
                <li key={cap}>{cap}</li>
              ))}
            </ul>
          </div>
          <div className="rounded-xl border border-border/80 bg-secondary/40 p-4 text-xs text-muted-foreground">
            Database models and foreign-key relationships for this module are already migrated in
            Phase 1. Interactive workflows and agent endpoints will be added in Phase {phase}.
          </div>
          <div>
            <Link to="/">
              <Button variant="outline">
                <ArrowLeft className="h-4 w-4" />
                Back to Dashboard
              </Button>
            </Link>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
