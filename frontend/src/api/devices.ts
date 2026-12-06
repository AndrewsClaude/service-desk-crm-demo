import { apiFetch } from "./client";
import type { Device, DeviceCard, DeviceSummary, DeviceType, Page } from "./types";

export interface DeviceInput {
  client_id: number;
  type: DeviceType;
  brand: string;
  model: string;
  serial_number?: string | null;
  notes?: string | null;
}

export function listDevices(params: {
  clientId?: number;
  type?: DeviceType | "";
  search?: string;
  page: number;
  pageSize: number;
}): Promise<Page<DeviceSummary>> {
  const query = new URLSearchParams({
    page: String(params.page),
    page_size: String(params.pageSize),
  });
  if (params.clientId) {
    query.set("client_id", String(params.clientId));
  }
  if (params.type) {
    query.set("type", params.type);
  }
  if (params.search?.trim()) {
    query.set("search", params.search.trim());
  }
  return apiFetch<Page<DeviceSummary>>(`/devices?${query.toString()}`);
}

export function getDevice(deviceId: number): Promise<DeviceCard> {
  return apiFetch<DeviceCard>(`/devices/${deviceId}`);
}

export function createDevice(body: DeviceInput): Promise<Device> {
  return apiFetch<Device>("/devices", { method: "POST", body });
}

export function updateDevice(
  deviceId: number,
  body: Partial<Omit<DeviceInput, "client_id">>,
): Promise<Device> {
  return apiFetch<Device>(`/devices/${deviceId}`, { method: "PATCH", body });
}
