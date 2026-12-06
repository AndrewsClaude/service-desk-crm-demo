import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import hash_password
from app.db.enums import Role
from app.db.models.user import User
from app.main import create_app

TEST_PASSWORD = "Password123!"
CSRF_HEADERS = {"X-Requested-With": "XMLHttpRequest"}

TRUNCATE = (
    "TRUNCATE TABLE audit_logs, idempotency_keys, refunds, payments, stock_movements, "
    "order_parts, cost_estimates, repair_works, diagnostics, order_assignments, "
    "order_status_history, attachments, repair_orders, devices, clients, sessions, users, parts "
    "RESTART IDENTITY CASCADE"
)


def base_database_url() -> str:
    return os.environ.get("DATABASE_URL", get_settings().database_url)


def test_database_url() -> str:
    override = os.environ.get("TEST_DATABASE_URL")
    if override:
        return override
    base = make_url(base_database_url())
    return base.set(database=f"{base.database}_test").render_as_string(hide_password=False)


def ensure_test_database(url: str) -> None:
    target = make_url(url)
    maintenance = target.set(database="postgres")
    engine = create_engine(maintenance, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            exists = connection.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": target.database},
            ).scalar()
            if not exists:
                safe_name = str(target.database).replace('"', '""')
                connection.execute(text(f'CREATE DATABASE "{safe_name}"'))
    finally:
        engine.dispose()


def migrate_test_database(url: str) -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option("script_location", str(backend_dir / "alembic"))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


@pytest.fixture(scope="session")
def database_url() -> str:
    url = test_database_url()
    ensure_test_database(url)
    migrate_test_database(url)
    return url


@pytest.fixture(scope="session")
def engine(database_url):
    eng = create_engine(database_url, pool_pre_ping=True)
    yield eng
    eng.dispose()


@pytest.fixture(autouse=True)
def clean_db(engine):
    with engine.begin() as conn:
        conn.execute(text(TRUNCATE))
    yield
    with engine.begin() as conn:
        conn.execute(text(TRUNCATE))


@pytest.fixture
def db(engine):
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = factory()
    yield session
    session.close()


def build_client(engine) -> TestClient:
    app = create_app()
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override():
        session = factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override
    return TestClient(app, headers=CSRF_HEADERS)


@pytest.fixture
def client(engine):
    with build_client(engine) as test_client:
        yield test_client


@pytest.fixture
def make_client(engine):
    return lambda: build_client(engine)


@pytest.fixture
def make_user(db):
    def factory(
        role: Role = Role.master,
        username: str | None = None,
        password: str = TEST_PASSWORD,
        is_active: bool = True,
        full_name: str = "Тестовый Сотрудник",
    ) -> User:
        login = username or f"{role.value}-{uuid4().hex[:8]}"
        user = User(
            full_name=full_name,
            username=login,
            password_hash=hash_password(password),
            role=role,
            is_active=is_active,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    return factory


@pytest.fixture
def login(client):
    def do_login(username: str, password: str = TEST_PASSWORD):
        response = client.post(
            "/api/auth/login", json={"username": username, "password": password}
        )
        assert response.status_code == 200, response.text
        return response

    return do_login
