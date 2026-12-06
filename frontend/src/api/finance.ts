import { apiFetch } from "./client";
import type { Finance, Payment, Refund } from "./types";

export function getFinance(orderId: number): Promise<Finance> {
  return apiFetch<Finance>(`/orders/${orderId}/finance`);
}

export function getPayments(
  orderId: number,
): Promise<{ items: Payment[]; total: number }> {
  return apiFetch<{ items: Payment[]; total: number }>(
    `/orders/${orderId}/payments`,
  );
}

export interface PaymentInput {
  amount: string;
  method: "cash" | "card" | "transfer";
  paid_at?: string;
  comment?: string | null;
}

export function addPayment(
  orderId: number,
  body: PaymentInput,
  key: string,
): Promise<Payment> {
  return apiFetch<Payment>(`/orders/${orderId}/payments`, {
    method: "POST",
    body,
    headers: { "Idempotency-Key": key },
  });
}

export interface RefundInput {
  amount: string;
  reason: string;
}

export function addRefund(
  paymentId: number,
  body: RefundInput,
  key: string,
): Promise<Refund> {
  return apiFetch<Refund>(`/payments/${paymentId}/refunds`, {
    method: "POST",
    body,
    headers: { "Idempotency-Key": key },
  });
}
