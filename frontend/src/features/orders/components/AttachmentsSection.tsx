import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { ApiError } from "../../../api/client";
import {
  deleteAttachment,
  getAttachments,
  uploadAttachment,
} from "../../../api/orders";
import type { Attachment } from "../../../api/types";
import {
  Button,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Spinner,
  useToast,
} from "../../../components/ui";
import { formatDateTime } from "../../../lib/format";
import { queryKeys } from "../../../lib/queryKeys";
import { useMe } from "../../auth/useMe";

const ALLOWED = new Set(["image/jpeg", "image/png", "image/webp"]);
const MAX_BYTES = 10 * 1024 * 1024;

interface AttachmentsSectionProps {
  orderId: number;
}

export function AttachmentsSection({ orderId }: AttachmentsSectionProps) {
  const { data: user } = useMe();
  const queryClient = useQueryClient();
  const toast = useToast();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [selected, setSelected] = useState<number | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Attachment | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [broken, setBroken] = useState<number[]>([]);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.attachments(orderId),
    queryFn: () => getAttachments(orderId),
  });

  const items = (data?.items ?? []).filter(
    (item) => !broken.includes(item.id),
  );
  const active = items.find((item) => item.id === selected) ?? null;
  const canDelete = user?.role === "director" || user?.role === "manager";

  useEffect(() => {
    if (!active) {
      return;
    }
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setSelected(null);
      }
      if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
        event.preventDefault();
        const index = items.findIndex((item) => item.id === active.id);
        const delta = event.key === "ArrowRight" ? 1 : -1;
        const next = items[(index + delta + items.length) % items.length];
        setSelected(next.id);
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [active, items]);

  const refresh = async () => {
    await queryClient.invalidateQueries({
      queryKey: queryKeys.attachments(orderId),
    });
  };

  const uploadFiles = async (files: File[]) => {
    if (files.length === 0) {
      return;
    }
    for (const file of files) {
      if (!ALLOWED.has(file.type)) {
        toast.error("Поддерживаются JPEG, PNG, WebP");
        return;
      }
      if (file.size > MAX_BYTES) {
        toast.error("Файл больше 10 МБ");
        return;
      }
    }
    setUploading(true);
    try {
      for (const file of files) {
        await uploadAttachment(orderId, file);
      }
      await refresh();
      toast.success("Фотографии загружены");
    } catch (caught) {
      toast.error(
        caught instanceof ApiError
          ? caught.message
          : "Не удалось загрузить фотографии",
      );
    } finally {
      setUploading(false);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) {
      return;
    }
    setDeleting(true);
    try {
      await deleteAttachment(deleteTarget.id);
      if (selected === deleteTarget.id) {
        setSelected(null);
      }
      setDeleteTarget(null);
      await refresh();
      toast.success("Фотография удалена");
    } catch (caught) {
      toast.error(
        caught instanceof ApiError ? caught.message : "Не удалось удалить фото",
      );
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="flex flex-col gap-4">
      <div
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          void uploadFiles(Array.from(event.dataTransfer.files));
        }}
        className={`flex flex-col items-center gap-2 rounded-[var(--radius-md)] border border-dashed p-5 text-center transition ${
          dragging
            ? "border-[var(--color-primary)] bg-[var(--color-primary-soft)]"
            : "border-[var(--color-border-strong)]"
        }`}
      >
        <p className="text-sm text-[var(--color-muted)]">
          Перетащите фото сюда или выберите файл. JPEG, PNG, WebP, до 10 МБ.
        </p>
        <input
          ref={inputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          multiple
          className="sr-only"
          onChange={(event) =>
            void uploadFiles(Array.from(event.target.files ?? []))
          }
        />
        <Button
          variant="secondary"
          size="sm"
          loading={uploading}
          onClick={() => inputRef.current?.click()}
        >
          Выбрать фотографии
        </Button>
        {uploading ? (
          <div
            className="h-1 w-full max-w-xs overflow-hidden rounded-full bg-[var(--color-surface-muted)]"
            aria-label="Загрузка фотографий"
          >
            <div className="h-full w-1/2 animate-pulse bg-[var(--color-primary)]" />
          </div>
        ) : null}
      </div>

      {isLoading ? (
        <Spinner />
      ) : isError || !data ? (
        <ErrorState
          message={error instanceof Error ? error.message : "Ошибка загрузки"}
          onRetry={() => void refetch()}
        />
      ) : items.length === 0 ? (
        <EmptyState
          title="Фотографий пока нет"
          description="Добавьте снимки устройства до и после ремонта."
        />
      ) : (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          {items.map((item, index) => (
            <figure
              key={item.id}
              className="overflow-hidden rounded-[var(--radius-md)] border border-[var(--color-border)]"
            >
              <button
                type="button"
                className="block w-full bg-[var(--color-surface-muted)]"
                onClick={() => setSelected(item.id)}
                aria-label={`Открыть ${item.original_name}`}
              >
                <img
                  src={`/api/attachments/${item.id}/file`}
                  alt={item.original_name}
                  className="h-32 w-full object-cover"
                  onError={() =>
                    setBroken((current) =>
                      current.includes(item.id)
                        ? current
                        : [...current, item.id],
                    )
                  }
                />
              </button>
              <figcaption className="flex items-center justify-between gap-2 px-3 py-2 text-[12px]">
                <span className="truncate" title={item.original_name}>
                  {index + 1}. {item.original_name}
                </span>
                {canDelete ? (
                  <button
                    type="button"
                    className="text-[var(--color-danger)] hover:underline"
                    onClick={() => setDeleteTarget(item)}
                  >
                    Удалить
                  </button>
                ) : null}
              </figcaption>
            </figure>
          ))}
        </div>
      )}

      {active ? (
        <div
          className="fixed inset-0 z-50 flex flex-col items-center justify-center bg-slate-950/80 p-4"
          role="presentation"
          onMouseDown={() => setSelected(null)}
        >
          <div
            className="max-h-full max-w-4xl"
            onMouseDown={(event) => event.stopPropagation()}
          >
            <img
              src={`/api/attachments/${active.id}/file`}
              alt={active.original_name}
              className="max-h-[78vh] w-auto max-w-full rounded-[var(--radius-md)] object-contain"
            />
            <div className="mt-3 flex items-center justify-between gap-4 text-sm text-white">
              <span>
                {active.original_name} · {formatDateTime(active.created_at)}
              </span>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    const index = items.findIndex(
                      (item) => item.id === active.id,
                    );
                    const next = items[(index - 1 + items.length) % items.length];
                    setSelected(next.id);
                  }}
                >
                  ←
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    const index = items.findIndex(
                      (item) => item.id === active.id,
                    );
                    const next = items[(index + 1) % items.length];
                    setSelected(next.id);
                  }}
                >
                  →
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => setSelected(null)}
                >
                  Закрыть
                </Button>
              </div>
            </div>
          </div>
        </div>
      ) : null}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Удалить фотографию"
        description="Файл будет удалён без возможности восстановления."
        confirmLabel="Удалить"
        loading={deleting}
        onConfirm={() => void confirmDelete()}
        onClose={() => setDeleteTarget(null)}
      />
    </div>
  );
}
