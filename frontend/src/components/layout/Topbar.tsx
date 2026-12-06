import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { apiFetch } from "../../api/client";
import { useMe } from "../../features/auth/useMe";
import { queryKeys } from "../../lib/queryKeys";
import { ROLE_LABELS } from "../../lib/permissions";
import { Button } from "../ui";

interface TopbarProps {
  onMenuClick: () => void;
}

export function Topbar({ onMenuClick }: TopbarProps) {
  const { data: user } = useMe();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [loggingOut, setLoggingOut] = useState(false);

  const onLogout = async () => {
    setLoggingOut(true);
    try {
      await apiFetch("/auth/logout", { method: "POST" });
    } catch {
      // Сессия могла уже истечь — в любом случае возвращаем на вход.
    }
    queryClient.removeQueries({ queryKey: queryKeys.me });
    navigate("/login", { replace: true });
    setLoggingOut(false);
  };

  return (
    <header className="sticky top-0 z-10 flex h-14 items-center justify-between gap-3 border-b border-[var(--color-border)] bg-[var(--color-surface)]/95 px-4 backdrop-blur md:px-8">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onMenuClick}
          aria-label="Открыть меню"
          className="flex h-9 w-9 items-center justify-center rounded-[var(--radius-md)] border border-[var(--color-border-strong)] text-[var(--color-muted)] hover:bg-[var(--color-surface-muted)] md:hidden"
        >
          <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8">
            <path d="M4 7h16M4 12h16M4 17h16" strokeLinecap="round" />
          </svg>
        </button>
        <span className="hidden text-sm font-medium text-[var(--color-muted)] sm:inline">ServiceDesk CRM</span>
      </div>
      {user ? (
        <div className="flex items-center gap-3">
          <div className="min-w-0 text-right">
            <p className="hidden truncate text-sm font-medium text-[var(--color-text)] sm:block">
              {user.full_name}
            </p>
            <p className="text-[12px] text-[var(--color-muted)]">{ROLE_LABELS[user.role]}</p>
          </div>
          <Button variant="secondary" size="sm" loading={loggingOut} onClick={onLogout}>
            Выйти
          </Button>
        </div>
      ) : null}
    </header>
  );
}
