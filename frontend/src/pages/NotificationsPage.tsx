import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Check } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTraveller } from "@/context/TravellerContext";
import { listNotifications, markNotificationRead } from "@/lib/api";

export function NotificationsPage() {
  const queryClient = useQueryClient();
  const { activeTraveller } = useTraveller();

  const notesQuery = useQuery({
    queryKey: ["notifications", activeTraveller?.id ?? "all"],
    queryFn: () => listNotifications(activeTraveller?.id),
  });

  const markMutation = useMutation({
    mutationFn: markNotificationRead,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const notifications = notesQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">Notifications</h1>
        <p className="text-sm text-muted-foreground">
          Disruption alerts, approval requests, and trip advisories.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Bell className="h-4 w-4 text-primary" /> Alerts ({notifications.length})
          </CardTitle>
          <CardDescription>
            Unread notifications require your attention or review.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {notifications.length === 0 ? (
            <p className="text-sm text-muted-foreground">No notifications right now.</p>
          ) : (
            notifications.map((n) => (
              <div
                key={n.id}
                className={`flex flex-col justify-between gap-3 rounded-2xl border p-4 sm:flex-row sm:items-center ${
                  n.is_read ? "border-border/70 bg-background/50" : "border-amber-200 bg-amber-50/50"
                }`}
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={n.severity === "critical" ? "warning" : "default"}>
                      {n.category}
                    </Badge>
                    {!n.is_read && <Badge variant="success">Unread</Badge>}
                  </div>
                  <div className="text-sm font-semibold text-foreground">{n.title}</div>
                  <p className="text-xs text-muted-foreground">{n.message}</p>
                </div>

                <div className="flex shrink-0 items-center gap-2">
                  {n.action_url && (
                    <Link to={n.action_url}>
                      <Button size="sm" variant="outline">
                        Open
                      </Button>
                    </Link>
                  )}
                  {!n.is_read && (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => markMutation.mutate(n.id)}
                    >
                      <Check className="h-3.5 w-3.5" /> Mark Read
                    </Button>
                  )}
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
