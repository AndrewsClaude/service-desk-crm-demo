from app.core.security import hash_password, verify_password
from app.db.enums import Role
from app.modules.auth import service as auth_service
from app.modules.auth.service import create_session

TEST_PASSWORD = "Password123!"


def test_password_hash_is_not_reversible():
    hashed = hash_password("Secret123!")
    assert hashed != "Secret123!"
    assert verify_password("Secret123!", hashed) is True
    assert verify_password("Wrong123!", hashed) is False


def test_login_success_sets_cookie(client, make_user):
    make_user(Role.director, "director-login")

    response = client.post(
        "/api/auth/login", json={"username": "director-login", "password": TEST_PASSWORD}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["username"] == "director-login"
    assert body["user"]["role"] == "director"
    assert client.cookies.get("sd_session")
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Path=/" in cookie


def test_login_wrong_password_401(client, make_user):
    make_user(Role.manager, "manager-wrong")

    response = client.post(
        "/api/auth/login", json={"username": "manager-wrong", "password": "Wrong123!"}
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"
    assert "пароль" in response.json()["error"]["message"]


def test_login_inactive_user_401(client, make_user):
    make_user(Role.master, "master-inactive", is_active=False)

    response = client.post(
        "/api/auth/login", json={"username": "master-inactive", "password": TEST_PASSWORD}
    )

    assert response.status_code == 401


def test_login_checks_password_for_unknown_and_inactive(client, make_user, monkeypatch):
    make_user(Role.master, "master-inactive-timing", is_active=False)
    calls: list[str] = []
    real_verify = auth_service.verify_password

    def spy(password: str, password_hash: str) -> bool:
        calls.append(password)
        return real_verify(password, password_hash)

    monkeypatch.setattr(auth_service, "verify_password", spy)

    unknown = client.post(
        "/api/auth/login", json={"username": "unknown-user", "password": TEST_PASSWORD}
    )
    inactive = client.post(
        "/api/auth/login", json={"username": "master-inactive-timing", "password": TEST_PASSWORD}
    )

    assert unknown.status_code == 401
    assert inactive.status_code == 401
    assert len(calls) == 2


def test_login_trims_username(client, make_user):
    make_user(Role.manager, "trim-login")

    response = client.post(
        "/api/auth/login", json={"username": "  trim-login  ", "password": TEST_PASSWORD}
    )

    assert response.status_code == 200


def test_me_without_cookie_401(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_logout_without_session_is_noop(client):
    assert client.post("/api/auth/logout").status_code == 204


def test_logout_revokes_current_session_only(client, make_user, make_client):
    make_user(Role.manager, "manager-logout")
    client.post("/api/auth/login", json={"username": "manager-logout", "password": TEST_PASSWORD})
    token = client.cookies.get("sd_session")
    assert token

    with make_client() as other:
        other.post("/api/auth/login", json={"username": "manager-logout", "password": TEST_PASSWORD})
        assert client.post("/api/auth/logout").status_code == 204

        assert client.get("/api/auth/me").status_code == 401
        assert other.get("/api/auth/me").status_code == 200
        stale = other.get("/api/auth/me", headers={"Cookie": f"sd_session={token}"})
        assert stale.status_code == 401


def test_change_password_revokes_other_sessions(client, make_user, db, make_client):
    user = make_user(Role.manager, "manager-password")
    client.post("/api/auth/login", json={"username": "manager-password", "password": TEST_PASSWORD})
    assert client.get("/api/auth/me").status_code == 200

    other_token, _ = create_session(db, user)

    response = client.post(
        "/api/auth/change-password",
        json={"current_password": TEST_PASSWORD, "new_password": "NewPassword123!"},
    )
    assert response.status_code == 200
    assert client.get("/api/auth/me").status_code == 200

    with make_client() as second:
        revoked = second.get("/api/auth/me", headers={"Cookie": f"sd_session={other_token}"})
        assert revoked.status_code == 401

    with make_client() as third:
        old_login = third.post(
            "/api/auth/login", json={"username": "manager-password", "password": TEST_PASSWORD}
        )
        assert old_login.status_code == 401
        new_login = third.post(
            "/api/auth/login",
            json={"username": "manager-password", "password": "NewPassword123!"},
        )
        assert new_login.status_code == 200


def test_change_password_wrong_current_400(client, make_user, make_client):
    make_user(Role.manager, "manager-wrong-current")
    client.post(
        "/api/auth/login", json={"username": "manager-wrong-current", "password": TEST_PASSWORD}
    )

    response = client.post(
        "/api/auth/change-password",
        json={"current_password": "Wrong123!", "new_password": "NewPassword123!"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_current_password"

    with make_client() as second:
        old_login = second.post(
            "/api/auth/login",
            json={"username": "manager-wrong-current", "password": TEST_PASSWORD},
        )
        assert old_login.status_code == 200


def test_form_login_is_rejected_by_csrf(client):
    response = client.post(
        "/api/auth/login", data={"username": "director", "password": "whatever"}
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_rejected"
