import { apiFetch } from "./client";
import type { Page, Role, User, UserOption } from "./types";

export interface UserInput {
  full_name: string;
  username?: string;
  email?: string | null;
  password?: string;
  role?: Role;
  specialization?: string | null;
  is_active?: boolean;
}

export async function listMasters(): Promise<UserOption[]> {
  const response = await apiFetch<Page<UserOption>>("/users?is_active=true");
  return response.items.filter((item) => item.role === "master");
}

export async function listUsers(params: {
  role?: Role;
  isActive?: boolean;
  page?: number;
  pageSize?: number;
} = {}): Promise<Page<User>> {
  const search = new URLSearchParams();
  if (params.role) search.set("role", params.role);
  if (params.isActive !== undefined) {
    search.set("is_active", String(params.isActive));
  }
  search.set("page", String(params.page ?? 1));
  search.set("page_size", String(params.pageSize ?? 100));
  return apiFetch<Page<User>>(`/users?${search.toString()}`);
}

export async function createUser(input: UserInput): Promise<User> {
  return apiFetch<User>("/users", {
    method: "POST",
    body: {
      full_name: input.full_name,
      username: input.username,
      email: input.email || null,
      password: input.password,
      role: input.role,
      specialization: input.specialization || null,
    },
  });
}

export async function updateUser(id: number, input: UserInput): Promise<User> {
  return apiFetch<User>(`/users/${id}`, {
    method: "PATCH",
    body: {
      full_name: input.full_name,
      email: input.email || null,
      specialization: input.specialization || null,
      role: input.role,
      is_active: input.is_active,
    },
  });
}

export async function deactivateUser(id: number): Promise<User> {
  return apiFetch<User>(`/users/${id}/deactivate`, { method: "POST" });
}

export async function resetPassword(id: number, newPassword: string): Promise<void> {
  await apiFetch<{ message: string }>(`/users/${id}/reset-password`, {
    method: "POST",
    body: { new_password: newPassword },
  });
}
