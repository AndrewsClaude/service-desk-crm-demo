import { useEffect } from "react";

import { SidebarNav } from "./Sidebar";

interface MobileNavProps {
  open: boolean;
  onClose: () => void;
}

export function MobileNav({ open, onClose }: MobileNavProps) {
  useEffect(() => {
    if (!open) {
      return;
    }
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) {
    return null;
  }

  return (
    <div className="fixed inset-0 z-30 md:hidden" role="presentation">
      <div className="absolute inset-0 bg-slate-900/40" onClick={onClose} role="presentation" />
      <div className="absolute inset-y-0 left-0 flex w-64 flex-col bg-[var(--color-surface)] shadow-[var(--shadow-popover)]">
        <div className="flex h-14 items-center justify-between border-b border-[var(--color-border)] px-4">
          <span className="text-sm font-semibold text-[var(--color-text)]">ServiceDesk CRM</span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Закрыть меню"
            className="flex h-8 w-8 items-center justify-center rounded-[var(--radius-md)] text-[var(--color-muted)] hover:bg-[var(--color-surface-muted)]"
          >
            <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8">
              <path d="M6 6l12 12M18 6L6 18" strokeLinecap="round" />
            </svg>
          </button>
        </div>
        <SidebarNav onNavigate={onClose} />
      </div>
    </div>
  );
}
