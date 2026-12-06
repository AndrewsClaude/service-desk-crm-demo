export function Spinner({ label = "Загрузка…" }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-3 py-10 text-[var(--color-muted)]" role="status">
      <span
        className="h-5 w-5 animate-spin rounded-full border-2 border-[var(--color-border-strong)] border-t-[var(--color-primary)]"
        aria-hidden="true"
      />
      <span className="text-sm">{label}</span>
    </div>
  );
}
