from app.db.enums import DeviceType, Role
from app.db.models.client import Client
from app.db.models.device import Device

TEST_PASSWORD = "Password123!"


def _login(client, username: str) -> None:
    response = client.post(
        "/api/auth/login", json={"username": username, "password": TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text


def test_device_list_shows_client_name(client, login, make_user, db):
    manager = make_user(Role.manager, "devices-list-manager")
    client_row = Client(full_name="ООО Ромашка", phone="+79990001234")
    db.add(client_row)
    db.commit()
    db.refresh(client_row)
    device = Device(
        client_id=client_row.id,
        type=DeviceType.laptop,
        brand="HP",
        model="ProBook 450",
    )
    db.add(device)
    db.commit()
    login(manager.username)

    response = client.get("/api/devices")

    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["id"] == device.id
    assert items[0]["client_id"] == client_row.id
    assert items[0]["client_name"] == "ООО Ромашка"
