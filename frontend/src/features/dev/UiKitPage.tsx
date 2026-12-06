import { useState } from "react";

import { apiFetch, ApiError } from "../../api/client";
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Input,
  Modal,
  Select,
  Spinner,
  Textarea,
  useToast,
} from "../../components/ui";
import { PageHeader } from "../../components/layout/PageHeader";

export function UiKitPage() {
  const toast = useToast();
  const [modalOpen, setModalOpen] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [confirmLoading, setConfirmLoading] = useState(false);

  const checkApiError = async () => {
    try {
      await apiFetch("/does-not-exist");
    } catch (error) {
      if (error instanceof ApiError) {
        toast.error(error.message);
      }
    }
  };

  return (
    <div className="mx-auto w-full max-w-[1100px] px-4 py-8">
      <PageHeader
        title="Дизайн-система"
        description="Демонстрационная страница компонентов. Доступна только в режиме разработки."
      />

      <div className="flex flex-col gap-6">
        <Card title="Кнопки">
          <div className="flex flex-wrap items-center gap-3">
            <Button>Основная</Button>
            <Button variant="secondary">Вторичная</Button>
            <Button variant="ghost">Призрачная</Button>
            <Button variant="danger">Опасная</Button>
            <Button loading>Загрузка</Button>
            <Button size="sm">Малая</Button>
          </div>
        </Card>

        <Card title="Поля формы">
          <div className="grid gap-4 md:grid-cols-2">
            <Input label="Имя" placeholder="Иван Иванов" />
            <Input label="Телефон" placeholder="+7 (999) 123-45-67" hint="Обязательное поле клиента" />
            <Input label="E-mail" defaultValue="not-an-email" error="Некорректный адрес" />
            <Select label="Тип устройства" defaultValue="">
              <option value="" disabled>
                Выберите тип
              </option>
              <option value="smartphone">Смартфон</option>
              <option value="laptop">Ноутбук</option>
              <option value="tablet">Планшет</option>
              <option value="desktop">Настольный компьютер</option>
            </Select>
            <div className="md:col-span-2">
              <Textarea label="Описание проблемы" placeholder="Со слов клиента…" />
            </div>
          </div>
        </Card>

        <Card title="Статусы и состояния">
          <div className="flex flex-wrap items-center gap-2">
            <Badge>Новая</Badge>
            <Badge tone="info">В ремонте</Badge>
            <Badge tone="success">Готово</Badge>
            <Badge tone="warning">Ожидает согласования</Badge>
            <Badge tone="danger">Отменена</Badge>
          </div>
          <div className="mt-5 grid gap-4 md:grid-cols-2">
            <EmptyState title="Клиентов пока нет" description="Создайте первого клиента, чтобы принять устройство." />
            <ErrorState message="Не удалось загрузить список заявок." onRetry={() => undefined} />
          </div>
          <div className="mt-3">
            <Spinner />
          </div>
        </Card>

        <Card title="Уведомления и диалоги">
          <div className="flex flex-wrap gap-3">
            <Button variant="secondary" onClick={() => toast.success("Данные сохранены")}>
              Успех
            </Button>
            <Button variant="secondary" onClick={() => toast.error("Не удалось сохранить изменения")}>
              Ошибка
            </Button>
            <Button variant="secondary" onClick={() => setModalOpen(true)}>
              Модальное окно
            </Button>
            <Button variant="danger" onClick={() => setConfirmOpen(true)}>
              Подтверждение
            </Button>
            <Button variant="ghost" onClick={checkApiError}>
              Проверить ошибку API
            </Button>
          </div>
        </Card>
      </div>

      <Modal open={modalOpen} title="Модальное окно" onClose={() => setModalOpen(false)}>
        <div className="flex flex-col gap-4">
          <Input label="Пример поля" placeholder="Значение" />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>
              Закрыть
            </Button>
            <Button onClick={() => setModalOpen(false)}>Сохранить</Button>
          </div>
        </div>
      </Modal>

      <ConfirmDialog
        open={confirmOpen}
        title="Отменить заявку?"
        description="Действие изменит статус заявки и будет записано в журнал действий."
        confirmLabel="Отменить заявку"
        loading={confirmLoading}
        onClose={() => setConfirmOpen(false)}
        onConfirm={() => {
          setConfirmLoading(true);
          window.setTimeout(() => {
            setConfirmLoading(false);
            setConfirmOpen(false);
          }, 600);
        }}
      />
    </div>
  );
}
