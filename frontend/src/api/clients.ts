import { apiFetch } from "./client";
import type {
  ClientCard,
  ClientDevice,
  ClientDuplicateResponse,
  ClientListItem,
  Page,
} from "./types";

export interface ClientInput {
  full_name: string;
  phone: string;
  email?: string | null;
  note?: string | null;
}

export function listClients(params: {
  search?: string;
  page: number;
  pageSize: number;
}): Promise<Page<ClientListItem>> {
  const query = new URLSearchParams({
    page: String(params.page),
    page_size: String(params.pageSize),
  });
  if (params.search?.trim()) {
    query.set("search", params.search.trim());
  }
  return apiFetch<Page<ClientListItem>>(`/clients?${query.toString()}`);
}

export function getClient(clientId: number): Promise<ClientCard> {
  return apiFetch<ClientCard>(`/clients/${clientId}`);
}

export function createClient(body: ClientInput): Promise<ClientListItem> {
  return apiFetch<ClientListItem>("/clients", { method: "POST", body });
}

export function updateClient(
  clientId: number,
  body: Partial<ClientInput>,
): Promise<ClientListItem> {
  return apiFetch<ClientListItem>(`/clients/${clientId}`, {
    method: "PATCH",
    body,
  });
}

export function checkDuplicate(phone: string): Promise<ClientDuplicateResponse> {
  return apiFetch<ClientDuplicateResponse>(
    `/clients/check-duplicate?phone=${encodeURIComponent(phone)}`,
  );
}

export function listClientDevices(clientId: number): Promise<{ items: ClientDevice[] }> {
  return apiFetch<{ items: ClientDevice[] }>(`/clients/${clientId}/devices`);
}
