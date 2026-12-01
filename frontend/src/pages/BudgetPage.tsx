import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  PiggyBank,
  Plane,
  Plus,
  Sparkles,
  Trash2,
  Wallet,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTrip } from "@/context/TripContext";
import {
  addTripExpense,
  analyzeTripBudget,
  deleteTripExpense,
  getTripBudget,
  type ExpenseCategory,
} from "@/lib/api";

const CATEGORIES: ExpenseCategory[] = [
  "flights",
  "accommodation",
  "activities",
  "food",
  "shopping",
  "transport",
  "misc",
];

export function BudgetPage() {
  const queryClient = useQueryClient();
  const { trips, activeTripId, setActiveTripId } = useTrip();

  const [expCategory, setExpCategory] = useState<ExpenseCategory>("food");
  const [expDesc, setExpDesc] = useState("");
  const [expAmount, setExpAmount] = useState("");
  const [expType, setExpType] = useState<"actual" | "estimated">("actual");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const budgetQuery = useQuery({
    queryKey: ["trip-budget", activeTripId],
    queryFn: () => getTripBudget(activeTripId!),
    enabled: Boolean(activeTripId),
  });

  const refreshBudget = () => {
    void queryClient.invalidateQueries({ queryKey: ["trip-budget", activeTripId] });
  };

  const analyzeMutation = useMutation({
    mutationFn: () => analyzeTripBudget(activeTripId!),
    onSuccess: (resp) => {
      setFeedback({
        type: resp.overview.is_over_budget ? "err" : "ok",
        text:
          resp.agent_response.warnings[0] ??
          `Budget agent analyzed ${resp.overview.expenses.length} entries — budget is on track (${resp.overview.utilization_pct}% utilized).`,
      });
      refreshBudget();
    },
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  const addMutation = useMutation({
    mutationFn: () =>
      addTripExpense(activeTripId!, {
        category: expCategory,
        description: expDesc.trim(),
        amount_inr: Number(expAmount),
        expense_type: expType,
      }),
    onSuccess: (created) => {
      setExpDesc("");
      setExpAmount("");
      setFeedback({
        type: "ok",
        text: `Recorded ${created.expense_type} expense "${created.description}" (₹${created.amount_inr.toLocaleString("en-IN")}).`,
      });
      refreshBudget();
    },
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  const deleteMutation = useMutation({
    mutationFn: (expenseId: string) => deleteTripExpense(activeTripId!, expenseId),
    onSuccess: () => {
      setFeedback({ type: "ok", text: "Expense deleted and budget totals updated." });
      refreshBudget();
    },
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  if (!activeTripId || trips.length === 0) {
    return (
      <Card className="mx-auto max-w-2xl">
        <CardHeader>
          <CardTitle>No Active Trip Budget</CardTitle>
          <CardDescription>
            Create a trip first to estimate expenses, track actual spend, and get cost-saving
            recommendations.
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

  const overview = budgetQuery.data;

  const handleAddSubmit = (e: FormEvent) => {
    e.preventDefault();
    const amt = Number(expAmount);
    if (!expDesc.trim() || !Number.isFinite(amt) || amt <= 0) {
      setFeedback({ type: "err", text: "Enter a description and positive INR amount." });
      return;
    }
    addMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Budget Management</h1>
          <p className="text-sm text-muted-foreground">
            {overview ? overview.trip_title : "Loading trip budget..."} • Track estimated vs.
            actual INR spending and savings opportunities.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {trips.length > 1 && (
            <select
              aria-label="Select trip for budget"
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

          <Button
            size="sm"
            onClick={() => analyzeMutation.mutate()}
            disabled={analyzeMutation.isPending}
          >
            <Sparkles className="h-4 w-4" />
            {analyzeMutation.isPending ? "Analysing..." : "Run Budget Agent"}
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

      {overview && (
        <>
          {overview.is_over_budget && (
            <Card className="border-destructive/50 bg-destructive/10">
              <CardHeader className="py-4">
                <div className="flex items-center gap-2 text-destructive">
                  <AlertTriangle className="h-5 w-5" />
                  <CardTitle className="text-base">Budget Overrun Detected</CardTitle>
                </div>
                <CardDescription className="text-destructive/90">
                  Total estimated or actual spending exceeds your ₹
                  {overview.total_budget_inr.toLocaleString("en-IN")} limit. Review the cost-saving
                  adjustments below.
                </CardDescription>
              </CardHeader>
            </Card>
          )}

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center justify-between">
                  <span>Total Budget</span>
                  <Wallet className="h-4 w-4 text-primary" />
                </CardDescription>
                <CardTitle className="text-2xl">
                  ₹{overview.total_budget_inr.toLocaleString("en-IN")}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Alert threshold at {overview.alert_threshold_pct}%
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Estimated Itinerary Cost</CardDescription>
                <CardTitle className="text-2xl">
                  ₹{overview.estimated_total_inr.toLocaleString("en-IN")}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Remaining vs est.: ₹{overview.remaining_estimated_inr.toLocaleString("en-IN")}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Actual Spent</CardDescription>
                <CardTitle className="text-2xl">
                  ₹{overview.actual_spent_inr.toLocaleString("en-IN")}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Remaining cash: ₹{overview.remaining_actual_inr.toLocaleString("en-IN")}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Utilization</CardDescription>
                <CardTitle className="flex items-center gap-2 text-2xl">
                  {overview.utilization_pct}%
                  <Badge variant={overview.is_over_budget ? "warning" : "success"}>
                    {overview.is_over_budget ? (
                      "Over Budget"
                    ) : (
                      <>
                        <CheckCircle2 className="h-3 w-3" /> On Track
                      </>
                    )}
                  </Badge>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
                  <div
                    className={`h-full transition-all ${
                      overview.is_over_budget ? "bg-destructive" : "bg-primary"
                    }`}
                    style={{ width: `${Math.min(100, overview.utilization_pct)}%` }}
                  />
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Category Breakdown Visualization */}
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Category Allocation & Spend</CardTitle>
                <CardDescription>
                  Comparing planned allocations against synthetic estimates and actual expenses.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {overview.category_breakdown.map((cat) => {
                  const maxRef = Math.max(cat.allocated_inr, cat.estimated_inr, cat.actual_inr, 1);
                  const estPct = Math.min(100, Math.round((cat.estimated_inr / maxRef) * 100));
                  const actPct = Math.min(100, Math.round((cat.actual_inr / maxRef) * 100));
                  return (
                    <div key={cat.category} className="space-y-1.5">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold capitalize text-foreground">
                          {cat.category}
                        </span>
                        <span className="text-muted-foreground">
                          Est. ₹{cat.estimated_inr.toLocaleString("en-IN")} • Act. ₹
                          {cat.actual_inr.toLocaleString("en-IN")} / Alloc. ₹
                          {cat.allocated_inr.toLocaleString("en-IN")}
                        </span>
                      </div>
                      <div className="space-y-1">
                        <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
                          <div className="h-full bg-primary/50" style={{ width: `${estPct}%` }} />
                        </div>
                        {cat.actual_inr > 0 && (
                          <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
                            <div className="h-full bg-amber-600" style={{ width: `${actPct}%` }} />
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </CardContent>
            </Card>

            {/* Cost-Saving Recommendations */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <PiggyBank className="h-4 w-4 text-primary" />
                  Cost-Saving Adjustments
                </CardTitle>
                <CardDescription>
                  Generated by the Budget Management Agent from your itinerary & catalog.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {overview.suggestions.length === 0 ? (
                  <p className="text-sm text-muted-foreground">
                    Your itinerary is comfortably within budget with no swaps needed.
                  </p>
                ) : (
                  overview.suggestions.map((sug, idx) => (
                    <div
                      key={`${sug.title}-${idx}`}
                      className="rounded-xl border border-border/80 bg-secondary/30 p-3.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-foreground">{sug.title}</span>
                        <Badge variant="success">
                          Save ₹{sug.potential_savings_inr.toLocaleString("en-IN")}
                        </Badge>
                      </div>
                      <p className="mt-1 text-xs text-muted-foreground">{sug.rationale}</p>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </div>

          {/* Record Expense Form */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Record Expense</CardTitle>
              <CardDescription>
                Log actual payments or custom estimated items into the trip budget ledger.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleAddSubmit} className="grid gap-3 sm:grid-cols-5">
                <div className="space-y-1">
                  <label htmlFor="exp-cat" className="text-xs font-medium">
                    Category
                  </label>
                  <select
                    id="exp-cat"
                    value={expCategory}
                    onChange={(e) => setExpCategory(e.target.value as ExpenseCategory)}
                    className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
                  >
                    {CATEGORIES.map((cat) => (
                      <option key={cat} value={cat}>
                        {cat}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1 sm:col-span-2">
                  <label htmlFor="exp-desc" className="text-xs font-medium">
                    Description
                  </label>
                  <input
                    id="exp-desc"
                    type="text"
                    value={expDesc}
                    onChange={(e) => setExpDesc(e.target.value)}
                    placeholder="e.g., Dubai Metro Nol Gold Card"
                    className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
                    required
                  />
                </div>

                <div className="space-y-1">
                  <label htmlFor="exp-amt" className="text-xs font-medium">
                    Amount (₹ INR)
                  </label>
                  <input
                    id="exp-amt"
                    type="number"
                    min={1}
                    value={expAmount}
                    onChange={(e) => setExpAmount(e.target.value)}
                    placeholder="1200"
                    className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
                    required
                  />
                </div>

                <div className="space-y-1">
                  <label htmlFor="exp-type" className="text-xs font-medium">
                    Entry Type
                  </label>
                  <select
                    id="exp-type"
                    value={expType}
                    onChange={(e) => setExpType(e.target.value as "actual" | "estimated")}
                    className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
                  >
                    <option value="actual">Actual Spend</option>
                    <option value="estimated">Estimated</option>
                  </select>
                </div>

                <div className="sm:col-span-5">
                  <Button type="submit" size="sm" disabled={addMutation.isPending}>
                    <Plus className="h-4 w-4" />
                    {addMutation.isPending ? "Recording..." : "Add Expense"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          {/* Expenses Ledger */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Expense Ledger ({overview.expenses.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="divide-y divide-border/60">
              {overview.expenses.map((exp) => (
                <div
                  key={exp.id}
                  className="flex flex-col justify-between gap-2 py-3 sm:flex-row sm:items-center"
                >
                  <div className="space-y-0.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={exp.expense_type === "actual" ? "default" : "muted"}>
                        {exp.expense_type}
                      </Badge>
                      <Badge variant="muted">{exp.category}</Badge>
                      {exp.is_synthetic && <Badge variant="warning">Synthetic</Badge>}
                      <span className="text-sm font-medium text-foreground">{exp.description}</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-sm font-semibold">
                      ₹{exp.amount_inr.toLocaleString("en-IN")}
                    </span>
                    <Button
                      size="sm"
                      variant="outline"
                      aria-label={`Delete expense ${exp.description}`}
                      onClick={() => deleteMutation.mutate(exp.id)}
                    >
                      <Trash2 className="h-3.5 w-3.5 text-destructive" />
                    </Button>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
