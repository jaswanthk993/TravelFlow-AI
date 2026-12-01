import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTraveller } from "@/context/TravellerContext";
import { listTrips, type TripSummary } from "@/lib/api";

interface TripContextValue {
  trips: TripSummary[];
  activeTrip: TripSummary | null;
  activeTripId: string | null;
  setActiveTripId: (id: string) => void;
  registerActiveTrip: (trip: TripSummary) => void;
  isLoading: boolean;
}

const TripContext = createContext<TripContextValue | undefined>(undefined);
const STORAGE_KEY = "travelflow_active_trip_id";

export function TripProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const { activeTraveller } = useTraveller();
  const [selectedTripId, setSelectedTripId] = useState<string | null>(() => {
    try {
      return localStorage.getItem(STORAGE_KEY);
    } catch {
      return null;
    }
  });

  const { data: trips = [], isLoading, isFetching } = useQuery({
    queryKey: ["trips", activeTraveller?.id ?? "all"],
    queryFn: () => listTrips(activeTraveller?.id),
  });

  useEffect(() => {
    if (isFetching || trips.length === 0) return;
    const exists = trips.some((t) => t.id === selectedTripId);
    if (!exists) {
      const firstId = trips[0].id;
      setSelectedTripId(firstId);
      try {
        localStorage.setItem(STORAGE_KEY, firstId);
      } catch {
        // ignore
      }
    }
  }, [trips, selectedTripId, isFetching]);

  const setActiveTripId = (id: string) => {
    setSelectedTripId(id);
    try {
      localStorage.setItem(STORAGE_KEY, id);
    } catch {
      // ignore
    }
  };

  const registerActiveTrip = (trip: TripSummary) => {
    queryClient.setQueryData<TripSummary[]>(["trips", activeTraveller?.id ?? "all"], (prev) => {
      const existing = prev ?? [];
      return [trip, ...existing.filter((t) => t.id !== trip.id)];
    });
    setActiveTripId(trip.id);
  };

  const activeTrip = trips.find((t) => t.id === selectedTripId) ?? trips[0] ?? null;

  return (
    <TripContext.Provider
      value={{
        trips,
        activeTrip,
        activeTripId: activeTrip?.id ?? selectedTripId,
        setActiveTripId,
        registerActiveTrip,
        isLoading,
      }}
    >
      {children}
    </TripContext.Provider>
  );
}

export function useTrip() {
  const ctx = useContext(TripContext);
  if (!ctx) {
    throw new Error("useTrip must be used within a TripProvider");
  }
  return ctx;
}
