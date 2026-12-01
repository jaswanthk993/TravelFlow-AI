import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  AlertTriangle,
  Bell,
  Bot,
  CalendarDays,
  CheckCircle2,
  Compass,
  GitCompare,
  History,
  LayoutDashboard,
  MapPin,
  Menu,
  Plane,
  SlidersHorizontal,
  Sparkles,
  UserRound,
  Wallet,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  phase: number;
  ready?: boolean;
}

const NAV_GROUPS: { title: string; items: NavItem[] }[] = [
  {
    title: "Overview",
    items: [
      { to: "/", label: "Dashboard", icon: LayoutDashboard, phase: 1, ready: true },
      { to: "/onboarding", label: "Onboarding", icon: Compass, phase: 2, ready: true },
    ],
  },
  {
    title: "Traveller & Planning",
    items: [
      { to: "/profile", label: "Traveller Profile", icon: UserRound, phase: 2, ready: true },
      { to: "/preferences", label: "Preferences", icon: SlidersHorizontal, phase: 2, ready: true },
      { to: "/trips/new", label: "Plan a Trip", icon: Plane, phase: 3, ready: true },
      { to: "/itinerary", label: "Itinerary", icon: CalendarDays, phase: 3, ready: true },
      { to: "/map", label: "Interactive Map", icon: MapPin, phase: 4, ready: true },
      { to: "/budget", label: "Budget", icon: Wallet, phase: 4, ready: true },
    ],
  },
  {
    title: "Autonomous Companion",
    items: [
      { to: "/assistant", label: "Travel Assistant", icon: Sparkles, phase: 5, ready: true },
      { to: "/disruptions", label: "Disruptions", icon: AlertTriangle, phase: 6, ready: true },
      { to: "/replanning", label: "Replanning", icon: GitCompare, phase: 7, ready: true },
      { to: "/approvals", label: "Approvals", icon: CheckCircle2, phase: 7, ready: true },
    ],
  },
  {
    title: "Activity & Records",
    items: [
      { to: "/notifications", label: "Notifications", icon: Bell, phase: 6, ready: true },
      { to: "/history", label: "Trip History", icon: History, phase: 3, ready: true },
      { to: "/agents", label: "Agent Activity", icon: Bot, phase: 5, ready: true },
    ],
  },
];

export function AppShell({
  backendConnected,
  modelProvider,
  activeTravellerName,
}: {
  backendConnected?: boolean;
  modelProvider?: string;
  activeTravellerName?: string | null;
}) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const navContent = (
    <div className="flex h-full flex-col justify-between">
      <div className="space-y-6">
        <div className="flex items-center gap-3 px-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-sm">
            <Compass className="h-5 w-5" />
          </div>
          <div>
            <div className="text-base font-bold tracking-tight text-foreground">TravelFlow AI</div>
            <div className="text-xs text-muted-foreground">Autonomous Travel Companion</div>
          </div>
        </div>

        <nav aria-label="Primary Navigation" className="space-y-5">
          {NAV_GROUPS.map((group) => (
            <div key={group.title} className="space-y-1.5">
              <div className="px-3 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                {group.title}
              </div>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === "/"}
                      onClick={() => setMobileMenuOpen(false)}
                      className={({ isActive }) =>
                        cn(
                          "flex items-center justify-between rounded-xl px-3 py-2 text-sm font-medium transition-colors",
                          isActive
                            ? "bg-primary/10 text-primary"
                            : "text-muted-foreground hover:bg-muted/80 hover:text-foreground"
                        )
                      }
                    >
                      <span className="flex items-center gap-2.5">
                        <Icon className="h-4 w-4 shrink-0" />
                        <span>{item.label}</span>
                      </span>
                      {!item.ready && (
                        <span className="rounded-md bg-muted px-1.5 py-0.5 text-[10px] font-semibold text-muted-foreground">
                          P{item.phase}
                        </span>
                      )}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>
      </div>

      <div className="rounded-xl border border-border/80 bg-secondary/40 p-3.5 text-xs">
        <div className="flex items-center justify-between font-medium text-foreground">
          <span>All 8 Phases Ready</span>
          <Badge variant={backendConnected ? "success" : "warning"}>
            {backendConnected ? "API Live" : "Connecting"}
          </Badge>
        </div>
        <p className="mt-1.5 text-muted-foreground">
          Provider: <span className="font-medium text-foreground">{modelProvider ?? "local"}</span>
        </p>
        <p className="mt-1 text-[11px] text-muted-foreground">
          Synthetic demo data is always explicitly labelled.
        </p>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-background">
      <div className="mx-auto flex min-h-screen max-w-[1440px]">
        {/* Desktop Sidebar */}
        <aside className="hidden w-72 shrink-0 border-r border-border/80 bg-card/70 p-5 lg:block">
          {navContent}
        </aside>

        {/* Mobile Drawer */}
        {mobileMenuOpen && (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <div
              className="fixed inset-0 bg-foreground/30 backdrop-blur-xs"
              onClick={() => setMobileMenuOpen(false)}
            />
            <aside className="relative z-10 w-72 bg-card p-5 shadow-xl">
              <div className="mb-4 flex justify-end">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setMobileMenuOpen(false)}
                  aria-label="Close navigation menu"
                >
                  <X className="h-4 w-4" />
                </Button>
              </div>
              {navContent}
            </aside>
          </div>
        )}

        {/* Main Content */}
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-20 flex items-center justify-between border-b border-border/80 bg-background/90 px-4 py-3.5 backdrop-blur-md sm:px-8">
            <div className="flex items-center gap-3">
              <Button
                variant="outline"
                size="sm"
                className="lg:hidden"
                onClick={() => setMobileMenuOpen(true)}
                aria-label="Open navigation menu"
              >
                <Menu className="h-4 w-4" />
              </Button>
              <div>
                <span className="text-sm font-semibold text-foreground">
                  Personal Multi-Agent Travel Companion
                </span>
                <span className="ml-2 hidden text-xs text-muted-foreground sm:inline">
                  • Dubai Demo Readiness • Phase 1 Build
                </span>
              </div>
            </div>
            <div className="flex items-center gap-2">
              {activeTravellerName && (
                <NavLink to="/profile">
                  <Badge variant="default">{activeTravellerName}</Badge>
                </NavLink>
              )}
              <Badge variant="warning">Synthetic Demo Mode</Badge>
            </div>
          </header>

          <main className="flex-1 p-4 sm:p-8">
            <Outlet />
          </main>
        </div>
      </div>
    </div>
  );
}
