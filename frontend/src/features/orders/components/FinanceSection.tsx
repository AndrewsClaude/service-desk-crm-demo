import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { getFinance, getPayments } from "../../../api/finance";
import type { Payment } from "../../../api/types";
import {
  Button,
  Card,
  ErrorState,
  Spinner,
} from "../../../components/ui";
import { formatMoney } from "../../../lib/format";
import { queryKeys } from "../../../lib/queryKeys";
import { useMe } from "../../auth/useMe";
import { PaymentForm } from "./PaymentForm";
import { PaymentsList } from "./PaymentsList";
import { RefundDialog } from "./RefundDialog";

const PAYMENT_LABELS = {
  unpaid: "Не оплачено",
  partial: "Частично оплачено",
  paid: "Оплачено",
};

interface FinanceSectionProps {
  orderId: number;
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4 py-1.5 text-sm">
      <span className="text-[var(--color-muted)]">{label}</span>
      <span className="font-medium">{value}</span>
    </div>
  );
}

export function FinanceSection({ orderId }: FinanceSectionProps) {
  const { data: user } = useMe();
  const queryClient = useQueryClient();
  const [formOpen, setFormOpen] = useState(false);
  const [refund, setRefund] = useState<{
    payment: Payment;
    available: number;
  } | null>(null);

  const canManage = user?.role === "director" || user?.role === "manager";
  const isMaster = user?.role === "master";

  const financeQuery = useQuery({
    queryKey: queryKeys.finance(orderId),
    queryFn: () => getFinance(orderId),
    enabled: Boolean(user) && !isMaster,
  });
  const paymentsQuery = useQuery({
    queryKey: queryKeys.payments(orderId),
    queryFn: () => getPayments(orderId),
    enabled: Boolean(user) && !isMaster,
  });

  const refresh = async () => {
    await queryClient.invalidateQueries({
      queryKey: queryKeys.finance(orderId),
    });
    await queryClient.invalidateQueries({
      queryKey: queryKeys.payments(orderId),
    });
    await queryClient.invalidateQueries({
      queryKey: queryKeys.refunds(orderId),
    });
    await queryClient.invalidateQueries({ queryKey: queryKeys.order(orderId) });
  };

  if (isMaster) {
    return null;
  }
  if (financeQuery.isLoading || paymentsQuery.isLoading) {
    return <Spinner />;
  }
  if (financeQuery.isError || paymentsQuery.isError || !financeQuery.data) {
    return (
      <ErrorState
        message={
          financeQuery.error instanceof Error
            ? financeQuery.error.message
            : "Ошибка загрузки финансов"
        }
        onRetry={() => {
          void financeQuery.refetch();
          void paymentsQuery.refetch();
        }}
      />
    );
  }

  const finance = financeQuery.data;
  const payments = paymentsQuery.data?.items ?? [];
  const balance = finance.balance === null ? 0 : Number(finance.balance);

  return (
    <Card
      title="Финансы"
      description="Оплаты, остаток и возвраты по заявке."
      actions={
        canManage && balance > 0 && !formOpen ? (
          <Button size="sm" onClick={() => setFormOpen(true)}>
            Оплатить
          </Button>
        ) : undefined
      }
    >
      <div className="flex flex-col gap-5">
        <div className="rounded-[var(--radius-md)] bg-[var(--color-surface-muted)] px-4 py-3">
          <Row label="Работы" value={formatMoney(finance.works_total)} />
          <Row label="Запчасти" value={formatMoney(finance.parts_total)} />
          <Row
            label="Себестоимость"
            value={formatMoney(finance.purchase_cost)}
          />
          <Row
            label="К оплате"
            value={
              finance.approved_total !== null
                ? formatMoney(finance.approved_total)
                : "не согласовано"
            }
          />
          <Row
            label="Оплачено"
            value={formatMoney(finance.paid_total)}
          />
          <Row
            label="Возвращено"
            value={formatMoney(finance.refunds_total)}
          />
          <Row
            label="Остаток"
            value={
              finance.balance !== null ? formatMoney(finance.balance) : "—"
            }
          />
          <Row
            label="Маржа"
            value={
              finance.margin !== null ? formatMoney(finance.margin) : "—"
            }
          />
          <div className="mt-2 border-t border-[var(--color-border)] pt-2 text-sm">
            <span className="text-[var(--color-muted)]">Статус оплаты: </span>
            <span className="font-medium">
              {PAYMENT_LABELS[finance.payment_state]}
            </span>
          </div>
        </div>

        {canManage && formOpen ? (
          <PaymentForm
            orderId={orderId}
            balance={finance.balance}
            onDone={() => {
              setFormOpen(false);
              void refresh();
            }}
          />
        ) : null}

        <div>
          <h3 className="mb-2 text-sm font-semibold">Платежи и возвраты</h3>
          <PaymentsList
            payments={payments}
            canRefund={canManage}
            onRefund={(payment, available) =>
              setRefund({ payment, available })
            }
          />
        </div>
      </div>

      <RefundDialog
        open={Boolean(refund)}
        payment={refund?.payment ?? null}
        available={refund?.available ?? 0}
        onClose={() => setRefund(null)}
        onRefunded={() => {
          setRefund(null);
          void refresh();
        }}
      />
    </Card>
  );
}
