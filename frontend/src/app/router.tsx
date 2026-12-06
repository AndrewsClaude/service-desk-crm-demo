import { Route, Routes } from "react-router-dom";

import { AppLayout } from "../components/layout/AppLayout";
import { LoginPage } from "../features/auth/LoginPage";
import { AnalyticsPage } from "../features/analytics/AnalyticsPage";
import { ClientCardPage } from "../features/clients/ClientCardPage";
import { ClientsPage } from "../features/clients/ClientsPage";
import { ForbiddenPage } from "../features/common/ForbiddenPage";
import { NotFoundPage } from "../features/common/NotFoundPage";
import { DeviceCardPage } from "../features/devices/DeviceCardPage";
import { DevicesPage } from "../features/devices/DevicesPage";
import { UiKitPage } from "../features/dev/UiKitPage";
import { InventoryPage } from "../features/inventory/InventoryPage";
import { PartCardPage } from "../features/inventory/PartCardPage";
import { OrderCardPage } from "../features/orders/OrderCardPage";
import { OrderCreatePage } from "../features/orders/OrderCreatePage";
import { OrdersPage } from "../features/orders/OrdersPage";
import { OverviewPage } from "../features/overview/OverviewPage";
import { SettingsPage } from "../features/settings/SettingsPage";
import { AuditPage } from "../features/staff/AuditPage";
import { StaffPage } from "../features/staff/StaffPage";
import { ProtectedRoute } from "./ProtectedRoute";
import { RequireResource } from "./RequireResource";

export function AppRouter() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<OverviewPage />} />
        <Route
          path="orders"
          element={
            <RequireResource resource="orders">
              <OrdersPage />
            </RequireResource>
          }
        />
        <Route
          path="orders/new"
          element={
            <RequireResource resource="orders_create">
              <OrderCreatePage />
            </RequireResource>
          }
        />
        <Route
          path="orders/:id"
          element={
            <RequireResource resource="orders">
              <OrderCardPage />
            </RequireResource>
          }
        />
        <Route
          path="clients"
          element={
            <RequireResource resource="clients">
              <ClientsPage />
            </RequireResource>
          }
        />
        <Route
          path="clients/:id"
          element={
            <RequireResource resource="clients">
              <ClientCardPage />
            </RequireResource>
          }
        />
        <Route
          path="devices"
          element={
            <RequireResource resource="devices">
              <DevicesPage />
            </RequireResource>
          }
        />
        <Route
          path="devices/:id"
          element={
            <RequireResource resource="devices">
              <DeviceCardPage />
            </RequireResource>
          }
        />
        <Route
          path="inventory"
          element={
            <RequireResource resource="inventory">
              <InventoryPage />
            </RequireResource>
          }
        />
        <Route
          path="inventory/:id"
          element={
            <RequireResource resource="inventory">
              <PartCardPage />
            </RequireResource>
          }
        />
        <Route
          path="analytics"
          element={
            <RequireResource resource="analytics">
              <AnalyticsPage />
            </RequireResource>
          }
        />
        <Route
          path="staff"
          element={
            <RequireResource resource="staff">
              <StaffPage />
            </RequireResource>
          }
        />
        <Route
          path="audit"
          element={
            <RequireResource resource="audit">
              <AuditPage />
            </RequireResource>
          }
        />
        <Route
          path="settings"
          element={
            <RequireResource resource="settings">
              <SettingsPage />
            </RequireResource>
          }
        />
      </Route>
      {import.meta.env.DEV ? <Route path="/ui" element={<UiKitPage />} /> : null}
      <Route path="/forbidden" element={<ForbiddenPage />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
