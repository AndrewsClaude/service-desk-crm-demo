import { useQuery } from "@tanstack/react-query";

import { apiFetch } from "../../api/client";
import type { User } from "../../api/types";
import { queryKeys } from "../../lib/queryKeys";

export function useMe() {
  return useQuery({
    queryKey: queryKeys.me,
    queryFn: () => apiFetch<User>("/auth/me"),
    retry: false,
  });
}
