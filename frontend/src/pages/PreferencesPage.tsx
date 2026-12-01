import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  Compass,
  Pencil,
  Plus,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useTraveller } from "@/context/TravellerContext";
import {
  createPreference,
  deletePreference,
  inferPreferences,
  listPreferences,
  updatePreference,
  type PreferenceCategory,
  type PreferenceSourceType,
  type TravellerPreference,
} from "@/lib/api";

const CATEGORIES: PreferenceCategory[] = [
  "interest",
  "budget",
  "transport",
  "dietary",
  "pace",
  "accommodation",
];

function formatPrefValue(valueJson: Record<string, unknown>): string {
  if (typeof valueJson.label === "string" && valueJson.label) return valueJson.label;
  if (typeof valueJson.amount_inr === "number") return `₹${valueJson.amount_inr.toLocaleString("en-IN")}`;
  if (typeof valueJson.mode === "string") return valueJson.mode.replace(/_/g, " ");
  if (typeof valueJson.pace === "string") return valueJson.pace;
  if (typeof valueJson.note === "string") return valueJson.note;
  return JSON.stringify(valueJson);
}

export function PreferencesPage() {
  const queryClient = useQueryClient();
  const { activeTraveller, isLoading: travellerLoading } = useTraveller();

  const [sourceFilter, setSourceFilter] = useState<"all" | PreferenceSourceType>("all");
  const [newCategory, setNewCategory] = useState<PreferenceCategory>("interest");
  const [newKey, setNewKey] = useState("");
  const [newLabel, setNewLabel] = useState("");
  const [inferNotes, setInferNotes] = useState("");
  const [editingPref, setEditingPref] = useState<TravellerPreference | null>(null);
  const [editLabel, setEditLabel] = useState("");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const prefsQuery = useQuery({
    queryKey: ["preferences", activeTraveller?.id],
    queryFn: () => listPreferences(activeTraveller!.id),
    enabled: Boolean(activeTraveller?.id),
  });

  const invalidateAll = () => {
    if (!activeTraveller) return;
    void queryClient.invalidateQueries({ queryKey: ["preferences", activeTraveller.id] });
    void queryClient.invalidateQueries({ queryKey: ["travellers"] });
  };

  const createMutation = useMutation({
    mutationFn: () =>
      createPreference(activeTraveller!.id, {
        category: newCategory,
        key: newKey.trim(),
        value_json: { label: newLabel.trim() || newKey.trim(), enabled: true },
        source_type: "explicit",
        confidence: 1.0,
        evidence_text: "Added manually by traveller in Preferences",
      }),
    onSuccess: (created) => {
      setNewKey("");
      setNewLabel("");
      setFeedback({ type: "ok", text: `Added explicit preference "${created.key}".` });
      invalidateAll();
    },
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  const inferMutation = useMutation({
    mutationFn: () => inferPreferences(activeTraveller!.id, inferNotes.trim()),
    onSuccess: (resp) => {
      const count = Number(resp.result.inferred_count ?? 0);
      setInferNotes("");
      setFeedback({
        type: "ok",
        text:
          count > 0
            ? `Personal Preference Agent inferred ${count} preference cue(s) from your notes.`
            : resp.warnings[0] ?? "No new preference cues inferred.",
      });
      invalidateAll();
    },
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  const updateMutation = useMutation({
    mutationFn: ({
      prefId,
      payload,
    }: {
      prefId: string;
      payload: Parameters<typeof updatePreference>[2];
    }) => updatePreference(activeTraveller!.id, prefId, payload),
    onSuccess: () => {
      setEditingPref(null);
      setFeedback({ type: "ok", text: "Preference updated." });
      invalidateAll();
    },
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  const deleteMutation = useMutation({
    mutationFn: (prefId: string) => deletePreference(activeTraveller!.id, prefId),
    onSuccess: () => {
      setFeedback({ type: "ok", text: "Preference deleted." });
      invalidateAll();
    },
    onError: (err: Error) => setFeedback({ type: "err", text: err.message }),
  });

  if (travellerLoading) {
    return <div className="text-sm text-muted-foreground">Loading preferences...</div>;
  }

  if (!activeTraveller) {
    return (
      <Card className="mx-auto max-w-2xl">
        <CardHeader>
          <CardTitle>No Active Traveller</CardTitle>
          <CardDescription>
            Complete onboarding first so TravelFlow AI can store and personalize your preferences.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Link to="/onboarding">
            <Button>
              <Compass className="h-4 w-4" /> Start Onboarding
            </Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  const allPrefs = prefsQuery.data ?? [];
  const filteredPrefs =
    sourceFilter === "all"
      ? allPrefs
      : allPrefs.filter((p) => p.source_type === sourceFilter);

  const explicitCount = allPrefs.filter((p) => p.source_type === "explicit").length;
  const inferredCount = allPrefs.filter((p) => p.source_type === "inferred").length;

  const handleAddSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!newKey.trim()) {
      setFeedback({ type: "err", text: "Please provide a preference key." });
      return;
    }
    createMutation.mutate();
  };

  const handleInferSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (inferNotes.trim().length < 3) {
      setFeedback({ type: "err", text: "Enter at least a short note for inference." });
      return;
    }
    inferMutation.mutate();
  };

  const startEdit = (pref: TravellerPreference) => {
    setEditingPref(pref);
    setEditLabel(formatPrefValue(pref.value_json));
  };

  const saveEdit = (pref: TravellerPreference) => {
    updateMutation.mutate({
      prefId: pref.id,
      payload: {
        value_json: { ...pref.value_json, label: editLabel.trim() || pref.key },
      },
    });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            Personal Preferences
          </h1>
          <p className="text-sm text-muted-foreground">
            Managing preferences for <strong>{activeTraveller.full_name}</strong>. Explicit user
            choices and agent-inferred cues are clearly separated.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant={sourceFilter === "all" ? "default" : "outline"}
            onClick={() => setSourceFilter("all")}
          >
            All ({allPrefs.length})
          </Button>
          <Button
            size="sm"
            variant={sourceFilter === "explicit" ? "default" : "outline"}
            onClick={() => setSourceFilter("explicit")}
          >
            Explicit ({explicitCount})
          </Button>
          <Button
            size="sm"
            variant={sourceFilter === "inferred" ? "default" : "outline"}
            onClick={() => setSourceFilter("inferred")}
          >
            Inferred ({inferredCount})
          </Button>
        </div>
      </div>

      {feedback && (
        <div
          className={`rounded-xl border px-4 py-3 text-sm ${
            feedback.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-destructive/40 bg-destructive/10 text-destructive"
          }`}
        >
          {feedback.text}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Add Explicit Preference */}
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Add Explicit Preference</CardTitle>
            <CardDescription>
              Saved with 100% confidence as an explicit traveller preference.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleAddSubmit} className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <label htmlFor="pref-cat" className="text-xs font-medium">
                    Category
                  </label>
                  <select
                    id="pref-cat"
                    value={newCategory}
                    onChange={(e) => setNewCategory(e.target.value as PreferenceCategory)}
                    className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
                  >
                    {CATEGORIES.map((cat) => (
                      <option key={cat} value={cat}>
                        {cat}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1">
                  <label htmlFor="pref-key" className="text-xs font-medium">
                    Key
                  </label>
                  <input
                    id="pref-key"
                    type="text"
                    value={newKey}
                    onChange={(e) => setNewKey(e.target.value)}
                    placeholder="e.g., street_food"
                    className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
                    required
                  />
                </div>
              </div>
              <div className="space-y-1">
                <label htmlFor="pref-label" className="text-xs font-medium">
                  Preference Value / Description
                </label>
                <input
                  id="pref-label"
                  type="text"
                  value={newLabel}
                  onChange={(e) => setNewLabel(e.target.value)}
                  placeholder="e.g., Authentic Emirati & Middle Eastern Street Food"
                  className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
                />
              </div>
              <Button type="submit" size="sm" disabled={createMutation.isPending}>
                <Plus className="h-4 w-4" />
                {createMutation.isPending ? "Adding..." : "Add Explicit Preference"}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Agent Inference From Notes */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Sparkles className="h-4 w-4 text-primary" />
              Infer Preferences from Travel Notes
            </CardTitle>
            <CardDescription>
              Ask the Personal Preference Agent to extract inferred cues with evidence. Explicit
              settings are never overwritten.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleInferSubmit} className="space-y-3">
              <textarea
                aria-label="Travel notes for preference inference"
                rows={3}
                value={inferNotes}
                onChange={(e) => setInferNotes(e.target.value)}
                placeholder="e.g., Looking for affordable vegetarian street food spots and metro access near AI museums."
                className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm"
              />
              <Button type="submit" size="sm" variant="secondary" disabled={inferMutation.isPending}>
                <Sparkles className="h-4 w-4 text-primary" />
                {inferMutation.isPending ? "Analysing..." : "Analyse Notes & Infer"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      {/* Stored Preferences List */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Stored Preferences</CardTitle>
          <CardDescription>
            Confirm inferred suggestions as explicit, edit values, or delete items at any time.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {prefsQuery.isLoading ? (
            <p className="text-sm text-muted-foreground">Loading stored preferences...</p>
          ) : filteredPrefs.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No preferences match the current filter.
            </p>
          ) : (
            <div className="space-y-3">
              {filteredPrefs.map((pref) => {
                const isExplicit = pref.source_type === "explicit";
                const isEditing = editingPref?.id === pref.id;

                return (
                  <div
                    key={pref.id}
                    className="flex flex-col justify-between gap-3 rounded-2xl border border-border/80 bg-background/60 p-4 sm:flex-row sm:items-center"
                  >
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant={isExplicit ? "success" : "warning"}>
                          {isExplicit
                            ? "Explicit"
                            : `Inferred (${Math.round(pref.confidence * 100)}%)`}
                        </Badge>
                        <Badge variant="muted">{pref.category}</Badge>
                        <span className="font-mono text-xs text-muted-foreground">{pref.key}</span>
                        {!pref.is_active && <Badge variant="muted">Paused</Badge>}
                      </div>

                      {isEditing ? (
                        <div className="flex items-center gap-2 pt-1">
                          <input
                            type="text"
                            value={editLabel}
                            onChange={(e) => setEditLabel(e.target.value)}
                            aria-label={`Edit value for ${pref.key}`}
                            className="rounded-lg border border-input bg-card px-2.5 py-1 text-sm"
                          />
                          <Button
                            size="sm"
                            onClick={() => saveEdit(pref)}
                            disabled={updateMutation.isPending}
                          >
                            <Check className="h-3.5 w-3.5" /> Save
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => setEditingPref(null)}
                          >
                            <X className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      ) : (
                        <div className="text-sm font-medium text-foreground">
                          {formatPrefValue(pref.value_json)}
                        </div>
                      )}

                      {pref.evidence_text && (
                        <p className="text-xs text-muted-foreground">Source: {pref.evidence_text}</p>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      {!isExplicit && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            updateMutation.mutate({
                              prefId: pref.id,
                              payload: {
                                source_type: "explicit",
                                confidence: 1.0,
                                evidence_text: "Confirmed as explicit by traveller",
                              },
                            })
                          }
                        >
                          <Check className="h-3.5 w-3.5" /> Confirm Explicit
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          updateMutation.mutate({
                            prefId: pref.id,
                            payload: { is_active: !pref.is_active },
                          })
                        }
                      >
                        {pref.is_active ? "Pause" : "Resume"}
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        aria-label={`Edit ${pref.key}`}
                        onClick={() => startEdit(pref)}
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        aria-label={`Delete ${pref.key}`}
                        onClick={() => deleteMutation.mutate(pref.id)}
                      >
                        <Trash2 className="h-3.5 w-3.5 text-destructive" />
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
