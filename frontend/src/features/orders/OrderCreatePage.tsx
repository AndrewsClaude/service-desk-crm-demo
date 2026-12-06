import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { listClientDevices, listClients } from "../../api/clients";
import { ApiError } from "../../api/client";
import { createOrder } from "../../api/orders";
import {
  DEVICE_TYPE_LABELS,
  type DeviceType,
} from "../../api/types";
import { listMasters } from "../../api/users";
import { PageHeader } from "../../components/layout/PageHeader";
import {
  Button,
  Card,
  Input,
  Select,
  Textarea,
  useToast,
} from "../../components/ui";
import { queryKeys } from "../../lib/queryKeys";

const SELECT_CLASSES =
  "h-10 w-full rounded-[var(--radius-md)] border border-[var(--color-border-strong)] bg-[var(--color-surface)] px-3 text-sm outline-none focus:border-[var(--color-primary)]";

type ClientMode = "existing" | "new";
type DeviceMode = "existing" | "new";

export function OrderCreatePage() {
  const navigate = useNavigate();
  const toast = useToast();

  const [clientMode, setClientMode] = useState<ClientMode>("existing");
  const [clientId, setClientId] = useState("");
  const [newClient, setNewClient] = useState({ full_name: "", phone: "", email: "" });
  const [deviceMode, setDeviceMode] = useState<DeviceMode>("existing");
  const [deviceId, setDeviceId] = useState("");
  const [newDevice, setNewDevice] = useState({
    type: "laptop" as DeviceType,
    brand: "",
    model: "",
    serial_number: "",
  });
  const [problem, setProblem] = useState("");
  const [intakeCondition, setIntakeCondition] = useState("");
  const [accessories, setAccessories] = useState("");
  const [masterIds, setMasterIds] = useState<number[]>([]);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const { data: clients } = useQuery({
    queryKey: [...queryKeys.clients, "options"],
    queryFn: () => listClients({ page: 1, pageSize: 100 }),
  });
  const { data: clientDevices } = useQuery({
    queryKey: queryKeys.clientDevices(Number(clientId)),
    queryFn: () => listClientDevices(Number(clientId)),
    enabled: clientMode === "existing" && Number(clientId) > 0,
  });
  const { data: masters = [] } = useQuery({
    queryKey: queryKeys.masters,
    queryFn: listMasters,
  });

  const devices = clientDevices?.items ?? [];
  const effectiveDeviceMode: DeviceMode =
    clientMode === "new" || devices.length === 0 ? "new" : deviceMode;

  const toggleMaster = (id: number) => {
    setMasterIds((current) =>
      current.includes(id)
        ? current.filter((item) => item !== id)
        : [...current, id],
    );
  };

  const submit = async () => {
    const nextErrors: Record<string, string> = {};
    if (clientMode === "existing" && !clientId) {
      nextErrors.client = "Выберите клиента";
    }
    if (clientMode === "new") {
      if (!newClient.full_name.trim()) {
        nextErrors.full_name = "Введите имя клиента";
      }
      if (!newClient.phone.trim()) {
        nextErrors.phone = "Введите телефон клиента";
      }
    }
    if (effectiveDeviceMode === "existing" && !deviceId) {
      nextErrors.device = "Выберите устройство";
    }
    if (effectiveDeviceMode === "new") {
      if (!newDevice.brand.trim()) {
        nextErrors.brand = "Введите бренд";
      }
      if (!newDevice.model.trim()) {
        nextErrors.model = "Введите модель";
      }
    }
    if (!problem.trim()) {
      nextErrors.problem = "Опишите проблему";
    }
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      return;
    }

    setSaving(true);
    setServerError(null);
    try {
      const payload = {
        client_id: clientMode === "existing" ? Number(clientId) : undefined,
        device_id:
          clientMode === "existing" && effectiveDeviceMode === "existing"
            ? Number(deviceId)
            : undefined,
        new_client:
          clientMode === "new"
            ? {
                full_name: newClient.full_name.trim(),
                phone: newClient.phone.trim(),
                email: newClient.email.trim() || null,
              }
            : undefined,
        new_device:
          effectiveDeviceMode === "new"
            ? {
                type: newDevice.type,
                brand: newDevice.brand.trim(),
                model: newDevice.model.trim(),
                serial_number: newDevice.serial_number.trim() || null,
              }
            : undefined,
        reported_problem: problem.trim(),
        intake_condition: intakeCondition.trim() || null,
        accessories: accessories.trim() || null,
        master_ids: masterIds,
      };
      const order = await createOrder(payload);
      toast.success(`Заявка ${order.number} создана`);
      navigate(`/orders/${order.id}`);
    } catch (caught) {
      setServerError(
        caught instanceof ApiError ? caught.message : "Не удалось создать заявку",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Новая заявка"
        description="Приём устройства в ремонт."
        actions={
          <Button variant="secondary" onClick={() => navigate("/orders")}>
            К списку
          </Button>
        }
      />

      <div className="flex flex-col gap-6">
        <Card title="Клиент">
          <div className="mb-4 flex gap-2">
            <Button
              size="sm"
              variant={clientMode === "existing" ? "primary" : "secondary"}
              onClick={() => setClientMode("existing")}
            >
              Из справочника
            </Button>
            <Button
              size="sm"
              variant={clientMode === "new" ? "primary" : "secondary"}
              onClick={() => {
                setClientMode("new");
                setDeviceMode("new");
              }}
            >
              Новый клиент
            </Button>
          </div>

          {clientMode === "existing" ? (
            <div className="flex flex-col gap-1.5">
              <label
                htmlFor="order-client"
                className="text-sm font-medium text-[var(--color-text)]"
              >
                Клиент
              </label>
              <select
                id="order-client"
                value={clientId}
                onChange={(event) => {
                  setClientId(event.target.value);
                  setDeviceId("");
                  setDeviceMode("existing");
                }}
                className={SELECT_CLASSES}
              >
                <option value="">Выберите клиента</option>
                {(clients?.items ?? []).map((client) => (
                  <option key={client.id} value={String(client.id)}>
                    {client.full_name} · {client.phone}
                  </option>
                ))}
              </select>
              {errors.client ? (
                <p className="text-[13px] text-[var(--color-danger)]">
                  {errors.client}
                </p>
              ) : null}
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-3">
              <Input
                label="Имя и фамилия"
                required
                value={newClient.full_name}
                onChange={(event) =>
                  setNewClient((current) => ({
                    ...current,
                    full_name: event.target.value,
                  }))
                }
                error={errors.full_name}
              />
              <Input
                label="Телефон"
                required
                placeholder="+7 (999) 123-45-67"
                value={newClient.phone}
                onChange={(event) =>
                  setNewClient((current) => ({
                    ...current,
                    phone: event.target.value,
                  }))
                }
                error={errors.phone}
              />
              <Input
                label="E-mail"
                type="email"
                value={newClient.email}
                onChange={(event) =>
                  setNewClient((current) => ({
                    ...current,
                    email: event.target.value,
                  }))
                }
              />
            </div>
          )}
        </Card>

        <Card title="Устройство">
          {clientMode === "existing" && devices.length > 0 ? (
            <div className="mb-4 flex gap-2">
              <Button
                size="sm"
                variant={effectiveDeviceMode === "existing" ? "primary" : "secondary"}
                onClick={() => setDeviceMode("existing")}
              >
                Из справочника
              </Button>
              <Button
                size="sm"
                variant={effectiveDeviceMode === "new" ? "primary" : "secondary"}
                onClick={() => setDeviceMode("new")}
              >
                Новое устройство
              </Button>
            </div>
          ) : null}

          {effectiveDeviceMode === "existing" ? (
            <div className="flex flex-col gap-1.5">
              <label
                htmlFor="order-device"
                className="text-sm font-medium text-[var(--color-text)]"
              >
                Устройство
              </label>
              <select
                id="order-device"
                value={deviceId}
                onChange={(event) => setDeviceId(event.target.value)}
                className={SELECT_CLASSES}
              >
                <option value="">Выберите устройство</option>
                {devices.map((device) => (
                  <option key={device.id} value={String(device.id)}>
                    {DEVICE_TYPE_LABELS[device.type]} · {device.brand}{" "}
                    {device.model}
                  </option>
                ))}
              </select>
              {errors.device ? (
                <p className="text-[13px] text-[var(--color-danger)]">
                  {errors.device}
                </p>
              ) : null}
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              <Select
                label="Тип устройства"
                value={newDevice.type}
                onChange={(event) =>
                  setNewDevice((current) => ({
                    ...current,
                    type: event.target.value as DeviceType,
                  }))
                }
              >
                {(Object.keys(DEVICE_TYPE_LABELS) as DeviceType[]).map((type) => (
                  <option key={type} value={type}>
                    {DEVICE_TYPE_LABELS[type]}
                  </option>
                ))}
              </Select>
              <Input
                label="Бренд"
                required
                value={newDevice.brand}
                onChange={(event) =>
                  setNewDevice((current) => ({
                    ...current,
                    brand: event.target.value,
                  }))
                }
                error={errors.brand}
              />
              <Input
                label="Модель"
                required
                value={newDevice.model}
                onChange={(event) =>
                  setNewDevice((current) => ({
                    ...current,
                    model: event.target.value,
                  }))
                }
                error={errors.model}
              />
              <Input
                label="Серийный номер"
                value={newDevice.serial_number}
                onChange={(event) =>
                  setNewDevice((current) => ({
                    ...current,
                    serial_number: event.target.value,
                  }))
                }
              />
            </div>
          )}
          {clientMode === "existing" && devices.length === 0 && clientId ? (
            <p className="mt-3 text-[13px] text-[var(--color-muted)]">
              У клиента ещё нет устройств — заполните данные нового устройства.
            </p>
          ) : null}
        </Card>

        <Card title="Приём">
          <div className="flex flex-col gap-4">
            <Textarea
              label="Описание проблемы"
              required
              rows={3}
              value={problem}
              onChange={(event) => setProblem(event.target.value)}
              error={errors.problem}
            />
            <Textarea
              label="Состояние при приёме"
              rows={2}
              value={intakeCondition}
              onChange={(event) => setIntakeCondition(event.target.value)}
            />
            <Textarea
              label="Комплектность и аксессуары"
              rows={2}
              value={accessories}
              onChange={(event) => setAccessories(event.target.value)}
            />
          </div>
        </Card>

        <Card title="Мастера">
          {masters.length === 0 ? (
            <p className="text-sm text-[var(--color-muted)]">
              Активных мастеров нет — заявку можно назначить позже.
            </p>
          ) : (
            <div className="flex flex-col gap-2">
              {masters.map((master) => (
                <label key={master.id} className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={masterIds.includes(master.id)}
                    onChange={() => toggleMaster(master.id)}
                    className="h-4 w-4"
                  />
                  {master.full_name}
                </label>
              ))}
            </div>
          )}
        </Card>

        {serverError ? (
          <p role="alert" className="text-sm text-[var(--color-danger)]">
            {serverError}
          </p>
        ) : null}

        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => navigate("/orders")}>
            Отмена
          </Button>
          <Button loading={saving} onClick={submit}>
            Создать заявку
          </Button>
        </div>
      </div>
    </div>
  );
}
