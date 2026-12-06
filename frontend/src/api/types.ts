export type Role = "director" | "manager" | "master";

export type DeviceType = "smartphone" | "laptop" | "tablet" | "desktop";

export const DEVICE_TYPE_LABELS: Record<DeviceType, string> = {
  smartphone: "Смартфон",
  laptop: "Ноутбук",
  tablet: "Планшет",
  desktop: "Компьютер",
};

export type OrderStatus =
  | "new"
  | "accepted"
  | "diagnostics"
  | "estimate_pending"
  | "waiting_parts"
  | "in_repair"
  | "ready"
  | "issued"
  | "cancelled";

export interface User {
  id: number;
  full_name: string;
  username: string;
  email: string | null;
  role: Role;
  specialization: string | null;
  is_active: boolean;
}

export interface UserOption {
  id: number;
  full_name: string;
  role: Role;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface ClientSummary {
  id: number;
  full_name: string;
  phone: string;
}

export interface Client {
  id: number;
  full_name: string;
  phone: string;
  email: string | null;
  note: string | null;
  created_at: string;
}

export interface ClientListItem extends Client {
  orders_count: number;
}

export interface ClientDevice {
  id: number;
  type: DeviceType;
  brand: string;
  model: string;
  serial_number: string | null;
}

export interface ClientOrder {
  id: number;
  number: string;
  status: OrderStatus;
  created_at: string;
}

export interface ClientCard extends Client {
  orders_count: number;
  devices: ClientDevice[];
  orders: ClientOrder[];
}

export interface ClientDuplicateMatch {
  id: number;
  full_name: string;
  phone: string;
}

export interface ClientDuplicateResponse {
  duplicate: boolean;
  clients: ClientDuplicateMatch[];
}

export interface DeviceSummary {
  id: number;
  client_id: number;
  client_name: string | null;
  type: DeviceType;
  brand: string;
  model: string;
  serial_number: string | null;
}

export interface Device extends DeviceSummary {
  notes: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface DeviceCard extends Device {
  client: ClientSummary;
  orders: ClientOrder[];
}

export interface OrderMaster {
  id: number;
  full_name: string;
  is_primary: boolean;
  assignment_id: number;
}

export interface OrderListItem {
  id: number;
  number: string;
  created_at: string;
  client: { id: number; full_name: string };
  device: { id: number; type: DeviceType; brand: string; model: string };
  reported_problem: string;
  status: OrderStatus;
  masters: OrderMaster[];
  approved_total: string | null;
  paid_total: string | null;
}

export interface Finance {
  works_total: string;
  parts_total: string;
  current_total: string;
  approved_total: string | null;
  payments_total: string;
  refunds_total: string;
  paid_total: string;
  purchase_cost: string;
  balance: string | null;
  margin: string | null;
  payment_state: "unpaid" | "partial" | "paid";
}

export interface Refund {
  id: number;
  payment_id: number;
  amount: string;
  reason: string;
  created_by: { id: number; full_name: string };
  created_at: string;
}

export interface Payment {
  id: number;
  amount: string;
  method: "cash" | "card" | "transfer";
  paid_at: string;
  created_by: { id: number; full_name: string };
  comment: string | null;
  created_at: string;
  refunds: Refund[];
}

export interface Work {
  id: number;
  order_id: number;
  title: string;
  description: string | null;
  executor: { id: number; full_name: string };
  performed_at: string;
  cost: string;
  comment: string | null;
  created_at: string;
}

export type EstimateStatus = "pending" | "approved" | "rejected" | "superseded";

export interface Estimate {
  id: number;
  status: EstimateStatus;
  works_total: string;
  parts_total: string;
  total: string;
  comment: string | null;
  proposed_by: { id: number; full_name: string };
  decided_by: { id: number; full_name: string } | null;
  decided_at: string | null;
  decision_comment: string | null;
  created_at: string;
}

export interface Part {
  id: number;
  name: string;
  sku: string;
  category: string;
  unit: string;
  quantity_on_hand: number;
  min_quantity: number | null;
  purchase_price?: string;
  sale_price: string;
  is_active: boolean;
  notes: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface StockMovement {
  id: number;
  part_id: number;
  type: "receipt" | "write_off" | "adjustment";
  quantity_delta: number;
  unit_purchase_price: string | null;
  unit_sale_price: string | null;
  order_id: number | null;
  order_part_id: number | null;
  user: { id: number; full_name: string };
  comment: string | null;
  created_at: string;
}

export interface OrderPartItem {
  id: number;
  part: { id: number; name: string; sku: string };
  quantity: number;
  unit_sale_price: string;
  status: "pending" | "approved" | "rejected" | "cancelled";
  requested_by: { id: number; full_name: string };
  decided_by: { id: number; full_name: string } | null;
  decided_at: string | null;
  decision_comment: string | null;
  created_at: string;
}

export interface OrderPart {
  id: number;
  part: { id: number; name: string; sku: string };
  quantity: number;
  unit_sale_price: string;
  unit_purchase_price?: string;
  status: "pending" | "approved" | "rejected" | "cancelled";
  requested_by: number;
  decided_by: number | null;
  decided_at: string | null;
  decision_comment: string | null;
}

export interface OrderCard {
  id: number;
  number: string;
  created_at: string;
  status: OrderStatus;
  client: { id: number; full_name: string; phone: string };
  device: {
    id: number;
    type: DeviceType;
    brand: string;
    model: string;
    serial_number: string | null;
  };
  reported_problem: string;
  intake_condition: string | null;
  accessories: string | null;
  accepted_at: string | null;
  completed_at: string | null;
  issued_at: string | null;
  cancel_reason: string | null;
  masters: OrderMaster[];
  available_transitions: OrderStatus[];
  diagnostics_count: number;
  works: Work[];
  parts: OrderPart[];
  finance: Finance | null;
}

export interface Attachment {
  id: number;
  original_name: string;
  content_type: string;
  size_bytes: number;
  uploaded_by: number;
  created_at: string;
}

export interface Diagnostic {
  id: number;
  order_id: number;
  author: { id: number; full_name: string };
  description: string;
  findings: string;
  proposed_works: string;
  needed_parts: string;
  estimated_cost: string | null;
  created_at: string;
}

export interface HistoryItem {
  from_status: OrderStatus | null;
  to_status: OrderStatus;
  changed_by: { id: number; full_name: string };
  comment: string | null;
  created_at: string;
}


export interface AnalyticsOrderRow {
  id: number;
  number: string;
  status: OrderStatus;
  created_at: string;
  client_name: string;
  device_name: string;
}

export interface AnalyticsSummary {
  date_from: string;
  date_to: string;
  orders_by_status: Record<OrderStatus, number>;
  created_count: number;
  completed_count: number;
  revenue?: string;
  recent_orders: AnalyticsOrderRow[];
  attention_orders: AnalyticsOrderRow[];
}

export interface MasterLoadRow {
  master_id: number;
  name: string;
  active_orders: number;
  works_count: number;
  share: string;
}

export interface RevenueSummary {
  date_from: string;
  date_to: string;
  payments_total: string;
  refunds_total: string;
  revenue: string;
}


export interface AuditLog {
  id: number;
  actor: User | null;
  action: string;
  entity_type: string;
  entity_id: number | null;
  summary: string;
  payload: Record<string, unknown> | null;
  created_at: string;
}
