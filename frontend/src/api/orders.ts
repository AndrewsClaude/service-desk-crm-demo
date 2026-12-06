import { apiFetch } from "./client";
import type {
  ClientCard,
  DeviceType,
  Attachment,
  Diagnostic,
  Estimate,
  HistoryItem,
  OrderCard,
  OrderListItem,
  OrderPartItem,
  OrderStatus,
  Page,
  Work,
} from "./types";

export interface OrderListParams {
  q?: string;
  status?: OrderStatus | "";
  masterId?: number;
  page: number;
  pageSize: number;
}

export interface OrderCreateInput {
  client_id?: number;
  device_id?: number;
  new_client?: { full_name: string; phone: string; email?: string | null };
  new_device?: {
    type: DeviceType;
    brand: string;
    model: string;
    serial_number?: string | null;
  };
  reported_problem: string;
  intake_condition?: string | null;
  accessories?: string | null;
  master_ids: number[];
}

export interface WorkInput {
  title: string;
  description?: string | null;
  executor_id?: number;
  performed_at?: string;
  cost: string;
  comment?: string | null;
}

export interface DiagnosticInput {
  description: string;
  findings: string;
  proposed_works: string;
  needed_parts: string;
  estimated_cost?: string | null;
}

export function listOrders(params: OrderListParams): Promise<Page<OrderListItem>> {
  const query = new URLSearchParams({
    page: String(params.page),
    page_size: String(params.pageSize),
  });
  if (params.q?.trim()) {
    query.set("q", params.q.trim());
  }
  if (params.status) {
    query.set("status", params.status);
  }
  if (params.masterId) {
    query.set("master_id", String(params.masterId));
  }
  return apiFetch<Page<OrderListItem>>(`/orders?${query.toString()}`);
}

export function getOrder(orderId: number): Promise<OrderCard> {
  return apiFetch<OrderCard>(`/orders/${orderId}`);
}

export function createOrder(body: OrderCreateInput): Promise<OrderCard> {
  return apiFetch<OrderCard>("/orders", { method: "POST", body });
}

export function changeStatus(
  orderId: number,
  status: OrderStatus,
  comment?: string,
): Promise<OrderCard> {
  return apiFetch<OrderCard>(`/orders/${orderId}/status`, {
    method: "POST",
    body: { status, comment },
  });
}

export function assignMasters(
  orderId: number,
  masterIds: number[],
): Promise<{ assignments: OrderCard["masters"] }> {
  return apiFetch<{ assignments: OrderCard["masters"] }>(
    `/orders/${orderId}/assignments`,
    { method: "POST", body: { master_ids: masterIds } },
  );
}

export function unassignMaster(
  orderId: number,
  assignmentId: number,
): Promise<{ message: string }> {
  return apiFetch<{ message: string }>(
    `/orders/${orderId}/assignments/${assignmentId}`,
    { method: "DELETE" },
  );
}

export function reopenOrder(orderId: number, reason: string): Promise<OrderCard> {
  return apiFetch<OrderCard>(`/orders/${orderId}/reopen`, {
    method: "POST",
    body: { reason },
  });
}

export function getHistory(orderId: number): Promise<{ items: HistoryItem[] }> {
  return apiFetch<{ items: HistoryItem[] }>(`/orders/${orderId}/history`);
}

export function getDiagnostics(orderId: number): Promise<{ items: Diagnostic[] }> {
  return apiFetch<{ items: Diagnostic[] }>(`/orders/${orderId}/diagnostics`);
}

export function addDiagnostic(
  orderId: number,
  body: DiagnosticInput,
): Promise<Diagnostic> {
  return apiFetch<Diagnostic>(`/orders/${orderId}/diagnostics`, {
    method: "POST",
    body,
  });
}

export function getWorks(orderId: number): Promise<{ items: Work[] }> {
  return apiFetch<{ items: Work[] }>(`/orders/${orderId}/works`);
}

export function addWork(orderId: number, body: WorkInput): Promise<Work> {
  return apiFetch<Work>(`/orders/${orderId}/works`, { method: "POST", body });
}

export function updateWork(workId: number, body: Partial<WorkInput>): Promise<Work> {
  return apiFetch<Work>(`/works/${workId}`, { method: "PATCH", body });
}

export function getEstimates(
  orderId: number,
): Promise<{ items: Estimate[]; total: number }> {
  return apiFetch<{ items: Estimate[]; total: number }>(
    `/orders/${orderId}/estimates`,
  );
}

export function proposeEstimate(
  orderId: number,
  comment?: string | null,
): Promise<Estimate> {
  return apiFetch<Estimate>(`/orders/${orderId}/estimates`, {
    method: "POST",
    body: { comment: comment?.trim() || null },
  });
}

export function approveEstimate(
  estimateId: number,
  comment?: string | null,
): Promise<Estimate> {
  return apiFetch<Estimate>(`/estimates/${estimateId}/approve`, {
    method: "POST",
    body: { comment: comment?.trim() || null },
  });
}

export function rejectEstimate(
  estimateId: number,
  comment: string,
): Promise<Estimate> {
  return apiFetch<Estimate>(`/estimates/${estimateId}/reject`, {
    method: "POST",
    body: { comment: comment.trim() },
  });
}

export function getAttachments(
  orderId: number,
): Promise<{ items: Attachment[] }> {
  return apiFetch<{ items: Attachment[] }>(`/orders/${orderId}/attachments`);
}

export function uploadAttachment(
  orderId: number,
  file: File,
): Promise<Attachment> {
  const body = new FormData();
  body.append("file", file);
  return apiFetch<Attachment>(`/orders/${orderId}/attachments`, {
    method: "POST",
    body,
  });
}

export function deleteAttachment(attachmentId: number): Promise<void> {
  return apiFetch<void>(`/attachments/${attachmentId}`, { method: "DELETE" });
}

export function getOrderParts(
  orderId: number,
): Promise<{ items: OrderPartItem[] }> {
  return apiFetch<{ items: OrderPartItem[] }>(`/orders/${orderId}/parts`);
}

export function requestOrderPart(
  orderId: number,
  partId: number,
  quantity: number,
): Promise<OrderPartItem> {
  return apiFetch<OrderPartItem>(`/orders/${orderId}/parts`, {
    method: "POST",
    body: { part_id: partId, quantity },
  });
}

export function approveOrderPart(
  orderId: number,
  orderPartId: number,
): Promise<OrderPartItem> {
  return apiFetch<OrderPartItem>(
    `/orders/${orderId}/parts/${orderPartId}/approve`,
    { method: "POST", body: {} },
  );
}

export function rejectOrderPart(
  orderId: number,
  orderPartId: number,
  reason: string,
): Promise<OrderPartItem> {
  return apiFetch<OrderPartItem>(
    `/orders/${orderId}/parts/${orderPartId}/reject`,
    { method: "POST", body: { reason } },
  );
}

export function cancelOrderPart(
  orderId: number,
  orderPartId: number,
): Promise<OrderPartItem> {
  return apiFetch<OrderPartItem>(
    `/orders/${orderId}/parts/${orderPartId}/cancel`,
    { method: "POST" },
  );
}

export type ClientCardData = ClientCard;
