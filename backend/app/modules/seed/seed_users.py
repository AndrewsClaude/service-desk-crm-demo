from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.security import hash_password
from app.db.enums import Role
from app.db.models.user import User

DEMO_USERS: tuple[tuple[str, str, Role, str | None], ...] = (
    ("director", "Егор Соколов", Role.director, "Управление сервисным центром"),
    ("manager", "Анна Морозова", Role.manager, None),
    ("manager2", "Сергей Лебедев", Role.manager, None),
    ("master", "Дмитрий Волков", Role.master, "Ремонт электроники"),
    ("master2", "Ольга Кузнецова", Role.master, "Планшеты и ноутбуки"),
    ("master3", "Артём Соколов", Role.master, "Смартфоны и компьютеры"),
)


def ensure_users(db: Session, password: str) -> int:
    created = 0
    for username, full_name, role, specialization in DEMO_USERS:
        user = db.scalar(select(User).where(User.username == username))
        if user is None:
            db.add(
                User(
                    full_name=full_name,
                    username=username,
                    password_hash=hash_password(password),
                    role=role,
                    specialization=specialization,
                )
            )
            created += 1
    db.flush()
    return created


def main() -> None:
    settings = get_settings()
    if not settings.seed_default_password:
        raise SystemExit(
            "SEED_DEFAULT_PASSWORD не задан: демонстрационные учётные записи не созданы"
        )

    with SessionLocal() as db:
        created = ensure_users(db, settings.seed_default_password)
        db.commit()

    print(f"Демонстрационные пользователи готовы, создано: {created}")


if __name__ == "__main__":
    main()
