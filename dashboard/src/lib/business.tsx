import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import { apiFetch, type Paginated } from "./api";
import { useAuth } from "./auth";

export type BusinessSummary = {
  id: number;
  name: string;
  name_bn: string;
  slug: string;
  role: string;
  escalation_email?: string;
  brand_color?: string;
};

export const BUSINESS_STORAGE_KEY = "asc.businessId";

export function getStoredBusinessId(): number | null {
  const raw = localStorage.getItem(BUSINESS_STORAGE_KEY);
  const value = Number(raw);
  return Number.isFinite(value) && value > 0 ? value : null;
}

export function setStoredBusinessId(id: number | null) {
  if (id) localStorage.setItem(BUSINESS_STORAGE_KEY, String(id));
  else localStorage.removeItem(BUSINESS_STORAGE_KEY);
}

type BusinessContextValue = {
  businesses: BusinessSummary[];
  businessId: number | null;
  current: BusinessSummary | null;
  loading: boolean;
  switchBusiness: (id: number) => void;
  reload: () => Promise<void>;
};

const BusinessContext = createContext<BusinessContextValue | null>(null);

export function BusinessProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [businesses, setBusinesses] = useState<BusinessSummary[]>([]);
  const [businessId, setBusinessId] = useState<number | null>(getStoredBusinessId());
  const [loading, setLoading] = useState(false);

  const reload = useCallback(async () => {
    if (!user) {
      setBusinesses([]);
      return;
    }
    setLoading(true);
    try {
      const data = await apiFetch<Paginated<BusinessSummary> | BusinessSummary[]>(
        "/api/v1/businesses/",
      );
      const list = Array.isArray(data) ? data : data.results;
      setBusinesses(list);
      const stored = getStoredBusinessId();
      const chosen = list.find((b) => b.id === stored) ?? list[0] ?? null;
      setBusinessId(chosen?.id ?? null);
      setStoredBusinessId(chosen?.id ?? null);
    } catch {
      setBusinesses([]);
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const switchBusiness = useCallback(
    (id: number) => {
      setBusinessId(id);
      setStoredBusinessId(id);
      void queryClient.invalidateQueries();
    },
    [queryClient],
  );

  const value = useMemo(
    () => ({
      businesses,
      businessId,
      current: businesses.find((b) => b.id === businessId) ?? null,
      loading,
      switchBusiness,
      reload,
    }),
    [businesses, businessId, loading, switchBusiness, reload],
  );

  return <BusinessContext.Provider value={value}>{children}</BusinessContext.Provider>;
}

export function useBusiness() {
  const value = useContext(BusinessContext);
  if (!value) throw new Error("useBusiness must be used inside BusinessProvider");
  return value;
}

export function useBusinessId(): number | null {
  const value = useContext(BusinessContext);
  return value ? value.businessId : getStoredBusinessId();
}

export function roleIsOwner(role: string | null | undefined): boolean {
  return role === "owner";
}
