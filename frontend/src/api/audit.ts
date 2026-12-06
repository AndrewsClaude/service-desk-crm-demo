import { apiFetch } from "./client";
import type { AuditLog, Page } from "./types";

export interface AuditFilters {
  entityType?: string;
  entityId?: string;
  actorId?: string;
  dateFrom?: string;
  dateTo?: string;
  page?: number;
  pageSize?: number;
}

export async function listAudit(filters: AuditFilters): Promise<Page<AuditLog>> {
  const params = new URLSearchParams();
  if (filters.entityType) params.set("entity_type", filters.entityType);
  if (filters.entityId) params.set("entity_id", filters.entityId);
  if (filters.actorId) params.set("actor_id", filters.actorId);
  if (filters.dateFrom) {
    params.set("date_from", `${filters.dateFrom}T00:00:00Z`);
  }
  if (filters.dateTo) {
    params.set("date_to", `${filters.dateTo}T23:59:59Z`);
  }
  params.set("page", String(filters.page ?? 1));
  params.set("page_size", String(filters.pageSize ?? 20));
  return apiFetch<Page<AuditLog>>(`/audit?${params.toString()}`);
}
