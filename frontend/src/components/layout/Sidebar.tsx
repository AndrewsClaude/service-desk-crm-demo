import { NavLink } from "react-router-dom";

import { useMe } from "../../features/auth/useMe";
import { can } from "../../lib/permissions";
import type { Resource } from "../../lib/permissions";

interface NavItem {
  to: string;
  label: string;
  resource: Resource;
  end?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Обзор", resource: "dashboard", end: true },
  { to: "/orders", label: "Заявки", resource: "orders" },
  { to: "/clients", label: "Клиенты", resource: "clients" },
  { to: "/devices", label: "Устройства", resource: "devices" },
  { to: "/inventory", label: "Склад", resource: "inventory" },
  { to: "/analytics", label: "Аналитика", resource: "analytics" },
  { to: "/staff", label: "Сотрудники", resource: "staff" },
  { to: "/audit", label: "Журнал действий", resource: "audit" },
  { to: "/settings", label: "Настройки", resource: "settings" },
];

export function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  const { data: user } = useMe();

  return (
    <nav className="flex flex-1 flex-col gap-1 overflow-y-auto px-3 py-4" aria-label="Основная навигация">
      {NAV_ITEMS.filter((item) => can(user?.role, item.resource)).map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          onClick={onNavigate}
          className={({ isActive }) =>
            `rounded-[var(--radius-md)] px-3 py-2 text-sm transition ${
              isActive
                ? "bg-[var(--color-primary-soft)] font-medium text-[var(--color-primary)]"
                : "text-[var(--color-muted)] hover:bg-[var(--color-surface-muted)] hover:text-[var(--color-text)]"
            }`
          }
        >
          {item.label}
        </NavLink>
      ))}
    </nav>
  );
}

export function Sidebar() {
  return (
    <aside className="fixed inset-y-0 left-0 z-20 hidden w-60 flex-col border-r border-[var(--color-border)] bg-[var(--color-surface)] md:flex">
      <div className="flex h-14 items-center gap-2 border-b border-[var(--color-border)] px-5">
        <span className="flex h-7 w-7 items-center justify-center rounded-[var(--radius-sm)] bg-[var(--color-primary)] text-[13px] font-semibold text-white">
          SD
        </span>
        <span className="text-sm font-semibold text-[var(--color-text)]">ServiceDesk CRM</span>
      </div>
      <SidebarNav />
      <div className="border-t border-[var(--color-border)] px-5 py-3 text-[12px] text-[var(--color-muted)]">
        Демонстрационный MVP
      </div>
    </aside>
  );
}
