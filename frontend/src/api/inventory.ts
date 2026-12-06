import { apiFetch } from "./client";
import type { Page, Part, StockMovement } from "./types";

export interface PartInput {
  name: string;
  sku: string;
  category: string;
  unit: string;
  purchase_price: string;
  sale_price: string;
  min_quantity?: number;
  notes?: string | null;
}

export interface PartListParams {
  search?: string;
  isActive?: boolean;
  page: number;
  pageSize: number;
}

export function listParts(params: PartListParams): Promise<Page<Part>> {
  const query = new URLSearchParams({
    page: String(params.page),
    page_size: String(params.pageSize),
  });
  if (params.search?.trim()) {
    query.set("search", params.search.trim());
  }
  if (params.isActive !== undefined) {
    query.set("is_active", String(params.isActive));
  }
  return apiFetch<Page<Part>>(`/parts?${query.toString()}`);
}

export async function listAllActiveParts(): Promise<Part[]> {
  const items: Part[] = [];
  let page = 1;
  for (;;) {
    const result = await listParts({
      page,
      pageSize: 100,
      isActive: true,
    });
    items.push(...result.items);
    if (items.length >= result.total || result.items.length === 0) {
      return items;
    }
    page += 1;
  }
}

export function getPart(partId: number): Promise<Part> {
  return apiFetch<Part>(`/parts/${partId}`);
}

export function createPart(body: PartInput): Promise<Part> {
  return apiFetch<Part>("/parts", { method: "POST", body });
}

export function updatePart(
  partId: number,
  body: Partial<PartInput>,
): Promise<Part> {
  return apiFetch<Part>(`/parts/${partId}`, { method: "PATCH", body });
}

export interface ReceiptInput {
  part_id: number;
  quantity: number;
  unit_purchase_price: string;
  unit_sale_price?: string | null;
  comment?: string | null;
}

export function receiveStock(
  body: ReceiptInput,
  key: string,
): Promise<{ movement: StockMovement; part: Part }> {
  return apiFetch<{ movement: StockMovement; part: Part }>("/stock/receipts", {
    method: "POST",
    body,
    headers: { "Idempotency-Key": key },
  });
}

export function listMovements(
  partId: number,
): Promise<{ items: StockMovement[]; total: number }> {
  return apiFetch<{ items: StockMovement[]; total: number }>(
    `/stock/movements?part_id=${partId}&page_size=100`,
  );
}
