import { Link } from "react-router-dom";

export function NotFoundPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[var(--color-bg)] px-4 text-center">
      <h1 className="text-2xl font-semibold text-[var(--color-text)]">Страница не найдена</h1>
      <p className="mt-2 max-w-md text-sm text-[var(--color-muted)]">
        Такой страницы нет или у вас нет доступа к ней.
      </p>
      <Link
        to="/"
        className="mt-6 rounded-[var(--radius-md)] bg-[var(--color-primary)] px-4 py-2 text-sm font-medium text-white hover:bg-[var(--color-primary-hover)]"
      >
        На главную
      </Link>
    </div>
  );
}
