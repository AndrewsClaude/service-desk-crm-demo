import type { OrderStatus } from "../api/types";
import type { BadgeTone } from "../components/ui";

export type { OrderStatus };

export const ORDER_STATUS_LABELS: Record<OrderStatus, string> = {
  new: "Новая",
  accepted: "Принята",
  diagnostics: "Диагностика",
  estimate_pending: "Ожидает согласования",
  waiting_parts: "Ожидание запчастей",
  in_repair: "В ремонте",
  ready: "Готово",
  issued: "Выдано",
  cancelled: "Отменена",
};

export const ORDER_STATUS_TONES: Record<OrderStatus, BadgeTone> = {
  new: "info",
  accepted: "info",
  diagnostics: "warning",
  estimate_pending: "warning",
  waiting_parts: "warning",
  in_repair: "info",
  ready: "success",
  issued: "neutral",
  cancelled: "danger",
};
