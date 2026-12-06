import { ApiError } from "../api/client";

export function fieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError)) {
    return {};
  }
  const errors: Record<string, string> = {};
  for (const detail of error.details) {
    if (detail.field) {
      errors[detail.field] = detail.message;
    }
  }
  return errors;
}

export function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  return fallback;
}
