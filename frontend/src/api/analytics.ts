import { useQuery } from "@tanstack/react-query";

import { apiFetch } from "./client";
import type {
  AnalyticsOrderRow,
  AnalyticsSummary,
  MasterLoadRow,
  RevenueSummary,
} from "./types";
import { queryKeys } from "../lib/queryKeys";

export interface AnalyticsPeriod {
  dateFrom?: string;
  dateTo?: string;
}

function queryString(period: AnalyticsPeriod): string {
  const params = new URLSearchParams();
  if (period.dateFrom) params.set("date_from", period.dateFrom);
  if (period.dateTo) params.set("date_to", period.dateTo);
  const query = params.toString();
  return query ? `?${query}` : "";
}

export function useAnalyticsSummary(period: AnalyticsPeriod) {
  return useQuery({
    queryKey: queryKeys.analyticsSummary(period),
    queryFn: async () => {
      return apiFetch<AnalyticsSummary>(`/analytics/summary${queryString(period)}`);
    },
  });
}

export function useMasterLoad(period: AnalyticsPeriod) {
  return useQuery({
    queryKey: queryKeys.masterLoad(period),
    queryFn: async () => {
      const data = await apiFetch<{ items: MasterLoadRow[] }>(
        `/analytics/master-load${queryString(period)}`,
      );
      return data.items;
    },
  });
}

export function useRevenue(period: AnalyticsPeriod, enabled = true) {
  return useQuery({
    queryKey: queryKeys.revenue(period),
    enabled,
    queryFn: async () => {
      return apiFetch<RevenueSummary>(`/analytics/revenue${queryString(period)}`);
    },
  });
}

export type { AnalyticsOrderRow };
