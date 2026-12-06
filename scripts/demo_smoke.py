#!/usr/bin/env python3
"""Smoke checks for the demo ServiceDesk CRM API.

Run against a seeded demo instance. The script creates demo clients, devices,
orders, parts and payments; it never deletes existing data.
"""

from __future__ import annotations

import http.cookiejar
import json
import os
import random
import string
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone


BASE = os.environ.get("SMOKE_BASE_URL", "http://127.0.0.1:8000/api").rstrip("/")
PASSWORD = (
    os.environ.get("SMOKE_DEMO_PASSWORD")
    or os.environ.get("SEED_DEFAULT_PASSWORD")
    or "Demo12345!"
)
SUFFIX = "".join(random.choices(string.digits, k=7))
PHONE = f"+7999{SUFFIX}"


class Api:
    def __init__(self) -> None:
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar)
        )

    def request(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        headers: dict[str, str] | None = None,
    ):
        data = None
        request_headers = {"X-Requested-With": "XMLHttpRequest"}
        if headers:
            request_headers.update(headers)
        if body is not None:
            data = json.dumps(body).encode()
            request_headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            f"{BASE}{path}", data=data, headers=request_headers, method=method
        )
        try:
            with self.opener.open(request, timeout=20) as response:
                raw = response.read()
                status = response.status
        except urllib.error.HTTPError as error:
            raw = error.read()
            status = error.code
        try:
            payload = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            payload = raw.decode(errors="replace")
        return status, payload

    def login(self, username: str) -> None:
        self.jar.clear()
        status, payload = self.request(
            "POST", "/auth/login", {"username": username, "password": PASSWORD}
        )
        check(f"login {username}", status == 200, status, payload)


def check(name: str, condition: bool, *details) -> None:
    if not condition:
        print(f"FAIL {name}: {details}")
        sys.exit(1)
    print(f"PASS {name}")


def api_login(username: str) -> Api:
    api = Api()
    api.login(username)
    return api


def main() -> None:
    director = Api()
    status, payload = director.request("GET", "/health")
    check("health", status == 200 and payload.get("db") == "ok", payload)
    director.login("director")
    status, me = director.request("GET", "/auth/me")
    check("director me", status == 200 and me["role"] == "director", payload)

    status, client = director.request(
        "POST", "/clients", {"full_name": f"Смоук {SUFFIX}", "phone": PHONE}
    )
    check("create client", status == 201, status, client)
    status, device = director.request(
        "POST",
        "/devices",
        {
            "client_id": client["id"],
            "type": "smartphone",
            "brand": "Smoke",
            "model": "Phone",
        },
    )
    check("create device", status == 201, status, device)
    status, order = director.request(
        "POST",
        "/orders",
        {
            "client_id": client["id"],
            "device_id": device["id"],
            "reported_problem": "Смоук-проверка",
        },
    )
    check("create order", status == 201, status, order)
    number = order["number"]
    check(
        "order number format",
        number.startswith("SD-") and len(number.split("-")[-1]) == 6,
        number,
    )

    status, users = director.request("GET", "/users?search=master")
    master_row = next(
        (row for row in users.get("items", []) if row["username"] == "master"),
        None,
    )
    check("master account exists", master_row is not None)
    status, _ = director.request(
        "POST", f"/orders/{order['id']}/assignments", {"master_ids": [master_row["id"]]}
    )
    check("assign master", status == 200, status)

    master = api_login("master")
    status, missing = master.request("GET", "/orders/999999999")
    check("foreign order hidden", status == 404, status, missing)
    status, forbidden = master.request("GET", f"/orders/{order['id']}/finance")
    check("master finance forbidden", status == 403, status, forbidden)
    status, receipt = director.request(
        "GET", f"/orders/{order['id']}/documents/receipt"
    )
    check(
        "receipt requires acceptance",
        status == 409 and receipt["error"]["code"] == "receipt_not_available",
        status,
        receipt,
    )

    manager = api_login("manager")
    status, _ = manager.request(
        "POST", f"/orders/{order['id']}/status", {"status": "accepted"}
    )
    check("accept order", status == 200, status)
    status, _ = manager.request(
        "POST", f"/orders/{order['id']}/status", {"status": "diagnostics"}
    )
    check("move to diagnostics", status == 200, status)

    status, part = director.request(
        "POST",
        "/parts",
        {
            "name": f"Смоук-деталь {SUFFIX}",
            "sku": f"SMOKE-{SUFFIX}",
            "category": "Платы",
            "unit": "шт",
            "purchase_price": "100.00",
            "sale_price": "200.00",
            "min_quantity": 0,
        },
    )
    check("create part", status == 201, status, part)
    status, requested = director.request(
        "POST",
        f"/orders/{order['id']}/parts",
        {"part_id": part["id"], "quantity": 2},
    )
    check("request part", status == 201, status, requested)
    status, insufficient = manager.request(
        "POST",
        f"/orders/{order['id']}/parts/{requested['id']}/approve",
    )
    check(
        "insufficient stock rejected",
        status == 409 and insufficient["error"]["code"] == "insufficient_stock",
        status,
        insufficient,
    )
    status, stock = director.request("GET", f"/parts?search=SMOKE-{SUFFIX}")
    check("stock unchanged", stock["items"][0]["quantity_on_hand"] == 0, stock)
    status, movement = director.request(
        "GET", f"/stock/movements?part_id={part['id']}"
    )
    check("no movement after failed approval", movement["total"] == 0, movement)

    status, _ = director.request(
        "POST",
        "/stock/receipts",
        {"part_id": part["id"], "quantity": 5, "unit_purchase_price": "100.00"},
    )
    check("receipt part without idempotency", status == 400, status)

    status, work = director.request(
        "POST",
        f"/orders/{order['id']}/works",
        {
            "title": "Смоук-работа",
            "cost": "100.00",
            "executor_id": master_row["id"],
        },
    )
    check("add work", status == 201, status, work)
    status, estimate = director.request(
        "POST", f"/orders/{order['id']}/estimates", {"comment": "Смоук"}
    )
    check("propose estimate", status == 201, status, estimate)
    status, approved = manager.request(
        "POST", f"/estimates/{estimate['id']}/approve", {"comment": "Смоук"}
    )
    check("approve estimate", status == 200, status, approved)
    check("approved total", approved["total"] == "100.00", approved)

    status, overpay = manager.request(
        "POST",
        f"/orders/{order['id']}/payments",
        {"amount": "100.01", "method": "cash"},
        {"Idempotency-Key": f"smoke-overpay-{SUFFIX}"},
    )
    check(
        "overpayment rejected",
        status == 400 and overpay["error"]["code"] == "amount_exceeds_balance",
        status,
        overpay,
    )
    status, payment = manager.request(
        "POST",
        f"/orders/{order['id']}/payments",
        {"amount": "100.00", "method": "cash"},
        {"Idempotency-Key": f"smoke-payment-{SUFFIX}"},
    )
    check("payment accepted", status == 201, status, payment)
    status, refund_over = manager.request(
        "POST",
        f"/payments/{payment['id']}/refunds",
        {"amount": "100.01", "reason": "Смоук возврат больше платежа"},
        {"Idempotency-Key": f"smoke-refund-over-{SUFFIX}"},
    )
    check(
        "refund exceeds payment rejected",
        status == 409 and refund_over["error"]["code"] == "refund_exceeds_payment",
        status,
        refund_over,
    )
    status, master_refund = master.request(
        "POST",
        f"/payments/{payment['id']}/refunds",
        {"amount": "10.00", "reason": "Смоук мастер"},
        {"Idempotency-Key": f"smoke-master-refund-{SUFFIX}"},
    )
    check("master refund forbidden", status == 403, status, master_refund)
    status, refund = manager.request(
        "POST",
        f"/payments/{payment['id']}/refunds",
        {"amount": "100.00", "reason": "Смоук полный возврат"},
        {"Idempotency-Key": f"smoke-refund-{SUFFIX}"},
    )
    check("full refund accepted", status == 201, status, refund)
    status, finance = manager.request("GET", f"/orders/{order['id']}/finance")
    check(
        "refund updates balance",
        finance["paid_total"] == "0.00" and finance["balance"] == "100.00",
        finance,
    )

    status, _ = director.request(
        "POST",
        f"/orders/{order['id']}/status",
        {"status": "cancelled", "comment": "Смоук отмена"},
    )
    check("cancel order", status == 200, status)
    status, reopened = master.request(
        "POST", f"/orders/{order['id']}/reopen", {"reason": "Смоук мастер"}
    )
    check("master reopen forbidden", status == 403, status, reopened)

    status, summary = director.request("GET", "/analytics/summary")
    check("director analytics", status == 200 and "orders_by_status" in summary)
    status, manager_analytics = manager.request("GET", "/analytics/summary")
    check(
        "manager analytics has revenue",
        status == 200 and manager_analytics.get("revenue") is not None,
        status,
    )
    status, master_analytics = master.request("GET", "/analytics/summary")
    check(
        "master analytics has no revenue",
        status == 200 and "revenue" not in master_analytics,
        master_analytics,
    )
    status, audit = director.request("GET", "/audit")
    check("director audit", status == 200 and audit["total"] > 0, status)
    status, manager_audit = manager.request("GET", "/audit")
    check("manager audit forbidden", status == 403, status)

    print("SMOKE PASS")


if __name__ == "__main__":
    main()
