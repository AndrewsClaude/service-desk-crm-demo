from datetime import UTC, datetime, timedelta

import pytest

from app.core.deps import assert_order_access, ensure_master_role, require_roles
from app.core.errors import BadRequest, Forbidden, NotFound
from app.core.security import hash_token, new_session_token
from app.db.enums import Role
from app.db.models.order import RepairOrder
from app.db.models.order_assignment import OrderAssignment
from app.db.models.session import Session as SessionModel

TEST_PASSWORD = "Password123!"


def _login(client, username: str, password: str = TEST_PASSWORD):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def test_ensure_master_role_accepts_only_active_masters(db, make_user):
    master = make_user(Role.master, "valid-master")
    manager = make_user(Role.manager, "not-a-master")
    inactive = make_user(Role.master, "inactive-master", is_active=False)

    assert ensure_master_role(db, master.id).id == master.id

    for user in (manager, inactive):
        with pytest.raises(BadRequest) as error:
            ensure_master_role(db, user.id)
        assert error.value.code == "invalid_master"

    with pytest.raises(BadRequest):
        ensure_master_role(db, 10**9)


def test_expired_session_401(client, make_user, db):
    user = make_user(Role.master, "master-expired")
    token = new_session_token()
    db.add(
        SessionModel(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )
    )
    db.commit()

    response = client.get("/api/auth/me", headers={"Cookie": f"sd_session={token}"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_unknown_role_denied():
    dependency = require_roles(Role.director)

    with pytest.raises(Forbidden):
        dependency(type("User", (), {"role": Role.master})())


def test_master_cannot_access_foreign_order_404(make_user):
    master = make_user(Role.master, "master-own")
    other = make_user(Role.master, "master-other")

    foreign = RepairOrder()
    foreign.assignments = [OrderAssignment(master_id=other.id, assigned_by=other.id, unassigned_at=None)]

    with pytest.raises(NotFound):
        assert_order_access(foreign, master)

    assigned = RepairOrder()
    assigned.assignments = [
        OrderAssignment(master_id=master.id, assigned_by=other.id, unassigned_at=None)
    ]
    assert_order_access(assigned, master)

    unassigned = RepairOrder()
    unassigned.assignments = [
        OrderAssignment(
            master_id=master.id,
            assigned_by=other.id,
            unassigned_at=datetime.now(UTC),
        )
    ]
    with pytest.raises(NotFound):
        assert_order_access(unassigned, master)


def test_deactivated_user_session_and_login_rejected(client, make_user, make_client):
    director = make_user(Role.director, "deact-director")
    master = make_user(Role.master, "deact-master")
    assert _login(client, director.username).status_code == 200

    with make_client() as master_client:
        assert _login(master_client, master.username).status_code == 200
        assert client.post(f"/api/users/{master.id}/deactivate").status_code == 200

        assert master_client.get("/api/auth/me").status_code == 401
        assert _login(master_client, master.username).status_code == 401


def test_reactivation_does_not_restore_old_session(client, make_user, make_client):
    director = make_user(Role.director, "react-director")
    master = make_user(Role.master, "react-master")
    assert _login(client, director.username).status_code == 200

    with make_client() as master_client:
        assert _login(master_client, master.username).status_code == 200
        assert client.post(f"/api/users/{master.id}/deactivate").status_code == 200
        assert client.patch(f"/api/users/{master.id}", json={"is_active": True}).status_code == 200

        assert master_client.get("/api/auth/me").status_code == 401


def test_role_change_revokes_sessions(client, make_user, make_client):
    director = make_user(Role.director, "role-director")
    master = make_user(Role.master, "role-master")
    assert _login(client, director.username).status_code == 200

    with make_client() as master_client:
        assert _login(master_client, master.username).status_code == 200
        changed = client.patch(f"/api/users/{master.id}", json={"role": "manager"})
        assert changed.status_code == 200

        assert master_client.get("/api/auth/me").status_code == 401


def test_compact_user_list_for_manager_and_master(client, make_user, make_client):
    make_user(Role.manager, "list-manager", full_name="Анна Менеджер")
    active = make_user(Role.master, "list-master-active", full_name="Активный Мастер")
    inactive = make_user(
        Role.master, "list-master-inactive", full_name="Неактивный Мастер", is_active=False
    )

    for username in ("list-manager", "list-master-active"):
        with make_client() as viewer:
            assert _login(viewer, username).status_code == 200
            response = viewer.get("/api/users")

            assert response.status_code == 200
            body = response.json()
            assert body["items"] == [
                {"id": active.id, "full_name": "Активный Мастер", "role": "master"}
            ]
            assert body["total"] == 1
            assert inactive.id not in {item["id"] for item in body["items"]}
