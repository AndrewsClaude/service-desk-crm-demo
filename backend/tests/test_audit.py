import json

from app.db.enums import Role

TEST_PASSWORD = "Password123!"


def _login(client, make_user, username: str, role: Role):
    user = make_user(role, username)
    response = client.post(
        "/api/auth/login", json={"username": username, "password": TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return user


def test_director_creates_manager(client, make_user):
    _login(client, make_user, "director-users", Role.director)

    response = client.post(
        "/api/users",
        json={
            "full_name": "Новый Менеджер",
            "username": "created-manager",
            "password": TEST_PASSWORD,
            "role": "manager",
        },
    )

    assert response.status_code == 201, response.text
    assert response.json()["role"] == "manager"

    listing = client.get("/api/users", params={"role": "manager"})
    assert listing.status_code == 200
    assert any(item["username"] == "created-manager" for item in listing.json()["items"])


def test_manager_cannot_create_user_403(client, make_user):
    _login(client, make_user, "manager-users", Role.manager)

    response = client.post(
        "/api/users",
        json={
            "full_name": "Запрещённый Сотрудник",
            "username": "forbidden-user",
            "password": TEST_PASSWORD,
            "role": "master",
        },
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_reset_password_changes_login(client, make_user, make_client):
    _login(client, make_user, "director-reset", Role.director)
    master = make_user(Role.master, "master-reset")

    with make_client() as master_client:
        assert master_client.post(
            "/api/auth/login",
            json={"username": "master-reset", "password": TEST_PASSWORD},
        ).status_code == 200

        response = client.post(
            f"/api/users/{master.id}/reset-password", json={"new_password": "ResetPass123!"}
        )
        assert response.status_code == 200, response.text
        assert master_client.get("/api/auth/me").status_code == 401

        old_login = master_client.post(
            "/api/auth/login",
            json={"username": "master-reset", "password": TEST_PASSWORD},
        )
        assert old_login.status_code == 401

        new_login = master_client.post(
            "/api/auth/login",
            json={"username": "master-reset", "password": "ResetPass123!"},
        )
        assert new_login.status_code == 200


def test_role_change_written_to_audit(client, make_user):
    _login(client, make_user, "director-role", Role.director)
    manager = make_user(Role.manager, "manager-promoted")

    changed = client.patch(f"/api/users/{manager.id}", json={"role": "master"})
    assert changed.status_code == 200, changed.text

    response = client.get("/api/audit", params={"entity_type": "user", "entity_id": manager.id})
    assert response.status_code == 200, response.text
    entries = response.json()["items"]
    entry = next(item for item in entries if item["action"] == "user.role_changed")
    assert entry["payload"] == {"old_role": "manager", "new_role": "master"}
    payload_dump = json.dumps(entry, ensure_ascii=False).lower()
    assert "password" not in payload_dump
    assert "hash" not in payload_dump


def test_create_user_trims_text_fields(client, make_user, make_client):
    _login(client, make_user, "director-trim", Role.director)

    response = client.post(
        "/api/users",
        json={
            "full_name": "  Иван Петров  ",
            "username": "  trimmed-user  ",
            "email": "  trim@example.test  ",
            "password": TEST_PASSWORD,
            "role": "manager",
            "specialization": "  Ремонт  ",
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["full_name"] == "Иван Петров"
    assert body["username"] == "trimmed-user"
    assert body["email"] == "trim@example.test"
    assert body["specialization"] == "Ремонт"

    with make_client() as second:
        login = second.post(
            "/api/auth/login", json={"username": " trimmed-user ", "password": TEST_PASSWORD}
        )
        assert login.status_code == 200


def test_director_cannot_deactivate_or_demote_self(client, make_user):
    director = _login(client, make_user, "self-director", Role.director)

    deactivate = client.post(f"/api/users/{director.id}/deactivate")
    assert deactivate.status_code == 409
    assert deactivate.json()["error"]["code"] == "cannot_deactivate_self"

    patch = client.patch(f"/api/users/{director.id}", json={"is_active": False})
    assert patch.status_code == 409
    assert patch.json()["error"]["code"] == "cannot_deactivate_self"

    demote = client.patch(f"/api/users/{director.id}", json={"role": "manager"})
    assert demote.status_code == 409
    assert demote.json()["error"]["code"] == "last_director"


def test_duplicate_username_and_email_409(client, make_user):
    _login(client, make_user, "dup-director", Role.director)
    payload = {
        "full_name": "Дубликат",
        "username": "dup-user",
        "email": "dup@example.test",
        "password": TEST_PASSWORD,
        "role": "manager",
    }

    assert client.post("/api/users", json=payload).status_code == 201

    username_dup = client.post(
        "/api/users", json={**payload, "email": "other@example.test"}
    )
    assert username_dup.status_code == 409
    assert username_dup.json()["error"]["code"] == "username_taken"

    email_dup = client.post("/api/users", json={**payload, "username": "dup-user-2"})
    assert email_dup.status_code == 409
    assert email_dup.json()["error"]["code"] == "email_taken"


def test_update_email_conflict_does_not_apply_role(client, make_user):
    _login(client, make_user, "rollback-director", Role.director)
    first = make_user(Role.manager, "rollback-first")
    second = make_user(Role.manager, "rollback-second")

    assert client.patch(
        f"/api/users/{first.id}", json={"email": "first@example.test"}
    ).status_code == 200

    response = client.patch(
        f"/api/users/{second.id}",
        json={"role": "master", "email": "first@example.test"},
    )
    assert response.status_code == 409

    listing = client.get("/api/users", params={"role": "manager"})
    assert second.id in {item["id"] for item in listing.json()["items"]}


def test_blank_email_is_treated_as_missing(client, make_user):
    _login(client, make_user, "director-email", Role.director)
    first = {
        "full_name": "Первый Сотрудник",
        "username": "blank-email-1",
        "email": "",
        "password": TEST_PASSWORD,
        "role": "manager",
    }
    second = {**first, "full_name": "Второй Сотрудник", "username": "blank-email-2"}

    assert client.post("/api/users", json=first).status_code == 201
    assert client.post("/api/users", json=second).status_code == 201


def test_update_email_conflict_409(client, make_user):
    _login(client, make_user, "director-email-2", Role.director)
    first = client.post(
        "/api/users",
        json={
            "full_name": "Первый Сотрудник",
            "username": "email-first",
            "email": "first@example.test",
            "password": TEST_PASSWORD,
            "role": "manager",
        },
    )
    second = client.post(
        "/api/users",
        json={
            "full_name": "Второй Сотрудник",
            "username": "email-second",
            "email": "second@example.test",
            "password": TEST_PASSWORD,
            "role": "manager",
        },
    )
    assert first.status_code == 201
    assert second.status_code == 201

    response = client.patch(
        f"/api/users/{second.json()['id']}", json={"email": "first@example.test"}
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"


def test_audit_has_no_update_or_delete_endpoints(client, make_user):
    _login(client, make_user, "director-audit", Role.director)

    # Эндпоинтов изменения и удаления журнала нет:FastAPI отвечает 404 или 405.
    assert client.put("/api/audit/1", json={}).status_code in {404, 405}
    assert client.delete("/api/audit/1").status_code in {404, 405}
