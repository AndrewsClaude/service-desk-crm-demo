from datetime import datetime, UTC
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.db.enums import DeviceType, OrderStatus, Role
from app.db.models.client import Client
from app.db.models.device import Device
from app.db.models.order import RepairOrder
from app.db.models.order_assignment import OrderAssignment

TEST_PASSWORD = "Password123!"
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 64


@pytest.fixture(autouse=True)
def uploads_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("UPLOADS_DIR", str(tmp_path))
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def _login(client, username: str) -> None:
    response = client.post(
        "/api/auth/login", json={"username": username, "password": TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text


def _order(db, author_id: int, master_id: int | None = None) -> RepairOrder:
    client_row = Client(full_name="Клиент Фото", phone="+79996660001")
    db.add(client_row)
    db.flush()
    device = Device(
        client_id=client_row.id,
        type=DeviceType.smartphone,
        brand="Apple",
        model="iPhone 13",
    )
    db.add(device)
    db.flush()
    order = RepairOrder(
        number="SD-2026-500001",
        client_id=client_row.id,
        device_id=device.id,
        reported_problem="Разбит экран",
        created_by=author_id,
        status=OrderStatus.diagnostics,
    )
    db.add(order)
    db.flush()
    if master_id is not None:
        db.add(
            OrderAssignment(
                order_id=order.id, master_id=master_id, assigned_by=author_id
            )
        )
    db.commit()
    db.refresh(order)
    return order


def _upload(
    client,
    order_id: int,
    content: bytes = JPEG,
    filename: str = "photo.jpg",
    content_type: str = "image/jpeg",
):
    return client.post(
        f"/api/orders/{order_id}/attachments",
        files={"file": (filename, content, content_type)},
    )


def test_upload_jpeg_saves_file_and_row(
    client, login, make_user, db, uploads_dir
):
    director = make_user(Role.director, "att-upload")
    order = _order(db, director.id)
    login(director.username)

    response = _upload(client, order.id)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["original_name"] == "photo.jpg"
    assert body["content_type"] == "image/jpeg"
    files = list(Path(uploads_dir).iterdir())
    assert len(files) == 1
    listing = client.get(f"/api/orders/{order.id}/attachments").json()["items"]
    assert listing[0]["id"] == body["id"]


def test_reject_pdf_415(client, login, make_user, db):
    director = make_user(Role.director, "att-pdf")
    order = _order(db, director.id)
    login(director.username)

    response = _upload(
        client, order.id, b"%PDF-1.4 test", "doc.pdf", "application/pdf"
    )

    assert response.status_code == 415
    assert response.json()["error"]["code"] == "invalid_file_type"


def test_reject_oversized_413(client, login, make_user, db):
    director = make_user(Role.director, "att-large")
    order = _order(db, director.id)
    login(director.username)

    response = _upload(client, order.id, JPEG + b"0" * (10 * 1024 * 1024))

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "file_too_large"


def test_reject_eleventh_file_409(client, login, make_user, db):
    director = make_user(Role.director, "att-limit")
    order = _order(db, director.id)
    login(director.username)
    for index in range(10):
        assert _upload(client, order.id, filename=f"p{index}.jpg").status_code == 201

    response = _upload(client, order.id, filename="extra.jpg")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "attachment_limit_reached"


def test_master_cannot_read_foreign_attachment_404(
    client, login, make_user, db
):
    director = make_user(Role.director, "att-master-director")
    master = make_user(Role.master, "att-master")
    order = _order(db, director.id)
    login(director.username)
    attachment_id = _upload(client, order.id).json()["id"]
    login(master.username)

    assert client.get(f"/api/attachments/{attachment_id}/file").status_code == 404
    assert client.get(f"/api/orders/{order.id}/attachments").status_code == 404


def test_deleted_attachment_removes_file(
    client, login, make_user, db, uploads_dir
):
    director = make_user(Role.director, "att-delete")
    order = _order(db, director.id)
    login(director.username)
    attachment_id = _upload(client, order.id).json()["id"]
    assert len(list(Path(uploads_dir).iterdir())) == 1

    response = client.delete(f"/api/attachments/{attachment_id}")

    assert response.status_code == 204
    assert list(Path(uploads_dir).iterdir()) == []
    assert client.get(f"/api/attachments/{attachment_id}/file").status_code == 404


def test_file_survives_reopen(client, login, make_user, db):
    director = make_user(Role.director, "att-reopen")
    order = _order(db, director.id)
    login(director.username)
    attachment_id = _upload(client, order.id).json()["id"]
    assert client.post(
        f"/api/orders/{order.id}/status",
        json={"status": "cancelled", "comment": "Тест"},
    ).status_code == 200
    assert client.post(
        f"/api/orders/{order.id}/reopen", json={"reason": "Снова в работу"}
    ).status_code == 200

    response = client.get(f"/api/attachments/{attachment_id}/file")

    assert response.status_code == 200
    assert response.content == JPEG
