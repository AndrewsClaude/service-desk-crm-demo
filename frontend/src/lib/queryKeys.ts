export const queryKeys = {
  me: ["auth", "me"] as const,
  clients: ["clients", "list"] as const,
  client: (id: number) => ["clients", id] as const,
  clientDevices: (clientId: number) => ["clients", clientId, "devices"] as const,
  devices: ["devices", "list"] as const,
  device: (id: number) => ["devices", id] as const,
  orders: ["orders", "list"] as const,
  order: (id: number) => ["orders", id] as const,
  orderHistory: (id: number) => ["orders", id, "history"] as const,
  diagnostics: (orderId: number) => ["orders", orderId, "diagnostics"] as const,
  works: (orderId: number) => ["orders", orderId, "works"] as const,
  estimates: (orderId: number) => ["orders", orderId, "estimates"] as const,
  finance: (orderId: number) => ["orders", orderId, "finance"] as const,
  payments: (orderId: number) => ["orders", orderId, "payments"] as const,
  refunds: (orderId: number) => ["orders", orderId, "refunds"] as const,
  attachments: (orderId: number) => ["orders", orderId, "attachments"] as const,
  masters: ["users", "masters"] as const,
  users: ["users", "list"] as const,
  audit: (filters: Record<string, string | number | undefined>) =>
    ["audit", "list", filters] as const,
  parts: ["parts", "list"] as const,
  orderParts: (orderId: number) => ["orders", orderId, "parts"] as const,
  part: (id: number) => ["parts", id] as const,
  movements: (partId: number) => ["parts", partId, "movements"] as const,
  analyticsSummary: (period: { dateFrom?: string; dateTo?: string }) =>
    ["analytics", "summary", period] as const,
  masterLoad: (period: { dateFrom?: string; dateTo?: string }) =>
    ["analytics", "master-load", period] as const,
  revenue: (period: { dateFrom?: string; dateTo?: string }) =>
    ["analytics", "revenue", period] as const,
};
