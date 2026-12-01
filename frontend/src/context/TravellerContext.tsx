import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { listTravellers, type TravellerProfile } from "@/lib/api";

interface TravellerContextValue {
  travellers: TravellerProfile[];
  activeTraveller: TravellerProfile | null;
  setActiveTravellerId: (id: string) => void;
  registerActiveTraveller: (profile: TravellerProfile) => void;
  isLoading: boolean;
  refetchTravellers: () => void;
}

const TravellerContext = createContext<TravellerContextValue | undefined>(undefined);
const STORAGE_KEY = "travelflow_active_traveller_id";

export function TravellerProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<string | null>(() => {
    try {
      return localStorage.getItem(STORAGE_KEY);
    } catch {
      return null;
    }
  });

  const {
    data: travellers = [],
    isLoading,
    isFetching,
    refetch,
  } = useQuery({
    queryKey: ["travellers"],
    queryFn: listTravellers,
  });

  useEffect(() => {
    if (isFetching || travellers.length === 0) return;
    const exists = travellers.some((t) => t.id === selectedId);
    if (!exists) {
      const firstId = travellers[0].id;
      setSelectedId(firstId);
      try {
        localStorage.setItem(STORAGE_KEY, firstId);
      } catch {
        // ignore storage errors
      }
    }
  }, [travellers, selectedId, isFetching]);

  const setActiveTravellerId = (id: string) => {
    setSelectedId(id);
    try {
      localStorage.setItem(STORAGE_KEY, id);
    } catch {
      // ignore storage errors
    }
  };

  const registerActiveTraveller = (profile: TravellerProfile) => {
    queryClient.setQueryData<TravellerProfile[]>(["travellers"], (prev) => {
      const existing = prev ?? [];
      const filtered = existing.filter((t) => t.id !== profile.id);
      return [profile, ...filtered];
    });
    setActiveTravellerId(profile.id);
  };

  const activeTraveller = travellers.find((t) => t.id === selectedId) ?? travellers[0] ?? null;

  return (
    <TravellerContext.Provider
      value={{
        travellers,
        activeTraveller,
        setActiveTravellerId,
        registerActiveTraveller,
        isLoading,
        refetchTravellers: () => {
          void refetch();
        },
      }}
    >
      {children}
    </TravellerContext.Provider>
  );
}

export function useTraveller() {
  const ctx = useContext(TravellerContext);
  if (!ctx) {
    throw new Error("useTraveller must be used within a TravellerProvider");
  }
  return ctx;
}
