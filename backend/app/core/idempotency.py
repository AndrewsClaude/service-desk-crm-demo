import hashlib
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import BadRequest, Conflict
from app.db.models.idempotency_key import IdempotencyKey
from app.db.models.user import User


def body_hash(body: dict[str, Any]) -> str:
    canonical = json.dumps(body, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def begin(
    db: Session,
    user: User,
    endpoint: str,
    key: str | None,
    body: dict[str, Any],
) -> IdempotencyKey | None:
    if not key or not key.strip():
        raise BadRequest("validation_failed", "Требуется заголовок Idempotency-Key")
    digest = body_hash(body)
    existing = db.scalar(
        select(IdempotencyKey).where(
            IdempotencyKey.user_id == user.id,
            IdempotencyKey.endpoint == endpoint,
            IdempotencyKey.key == key.strip(),
        )
    )
    if existing is not None:
        if existing.request_hash != digest:
            raise Conflict(
                "idempotency_conflict",
                "Ключ идемпотентности уже использован с другим телом",
            )
        if existing.response_status == 0:
            raise Conflict(
                "idempotency_in_progress",
                "Операция с этим ключом ещё выполняется",
            )
        return existing

    # Reserve the key before changing money or stock. The reservation and the
    # domain change are committed together by the service below, so a parallel
    # request with the same key cannot execute the operation twice.
    db.add(
        IdempotencyKey(
            key=key.strip(),
            user_id=user.id,
            endpoint=endpoint,
            request_hash=digest,
            response_status=0,
            response_body=None,
        )
    )
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(IdempotencyKey).where(
                IdempotencyKey.user_id == user.id,
                IdempotencyKey.endpoint == endpoint,
                IdempotencyKey.key == key.strip(),
            )
        )
        if existing is None:
            raise
        if existing.request_hash != digest:
            raise Conflict(
                "idempotency_conflict",
                "Ключ идемпотентности уже использован с другим телом",
            )
        if existing.response_status == 0:
            raise Conflict(
                "idempotency_in_progress",
                "Операция с этим ключом ещё выполняется",
            )
        return existing
    return None


def save(
    db: Session,
    user: User,
    endpoint: str,
    key: str,
    body: dict[str, Any],
    status: int,
    response: dict[str, Any],
) -> IdempotencyKey | None:
    digest = body_hash(body)
    record = db.scalar(
        select(IdempotencyKey).where(
            IdempotencyKey.user_id == user.id,
            IdempotencyKey.endpoint == endpoint,
            IdempotencyKey.key == key.strip(),
        )
    )
    if record is None:
        record = IdempotencyKey(
            key=key.strip(),
            user_id=user.id,
            endpoint=endpoint,
            request_hash=digest,
            response_status=status,
            response_body=response,
        )
        db.add(record)
    else:
        record.response_status = status
        record.response_body = response
    db.flush()
    return record
