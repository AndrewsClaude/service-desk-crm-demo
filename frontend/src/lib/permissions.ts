import type { Role } from "../api/types";

export type Resource =
  | "dashboard"
  | "orders"
  | "orders_create"
  | "clients"
  | "devices"
  | "staff"
  | "inventory"
  | "finance"
  | "analytics"
  | "audit"
  | "settings";

const MATRIX: Record<Resource, Role[]> = {
  dashboard: ["director", "manager", "master"],
  orders: ["director", "manager", "master"],
  orders_create: ["director", "manager"],
  clients: ["director", "manager"],
  devices: ["director", "manager"],
  staff: ["director"],
  inventory: ["director", "manager", "master"],
  finance: ["director", "manager"],
  analytics: ["director", "manager", "master"],
  audit: ["director"],
  settings: ["director", "manager", "master"],
};

export function can(role: Role | undefined, resource: Resource): boolean {
  if (!role) {
    return false;
  }
  return MATRIX[resource].includes(role);
}

export const ROLE_LABELS: Record<Role, string> = {
  director: "Руководитель",
  manager: "Менеджер",
  master: "Мастер",
};
