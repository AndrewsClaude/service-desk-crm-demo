from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import assert_order_access
from app.core.errors import AppError, Conflict, NotFound
from app.core.files import delete_file, save_bytes
from app.db.models.attachment import Attachment
from app.db.models.order import RepairOrder
from app.db.models.user import User
from app.modules.attachments import schemas


def _order(db: Session, order_id: int, actor: User) -> RepairOrder:
    order = db.get(RepairOrder, order_id)
    if order is None:
        raise NotFound("not_found", "Заявка не найдена")
    assert_order_access(order, actor)
    return order


def list_attachments(
    db: Session, order_id: int, actor: User
) -> list[Attachment]:
    _order(db, order_id, actor)
    return list(
        db.scalars(
            select(Attachment)
            .where(Attachment.order_id == order_id)
            .order_by(Attachment.created_at, Attachment.id)
        )
    )


def save_upload(
    db: Session, order_id: int, upload: UploadFile, actor: User
) -> Attachment:
    order = _order(db, order_id, actor)
    settings = get_settings()
    count = db.scalar(
        select(func.count(Attachment.id)).where(Attachment.order_id == order.id)
    ) or 0
    if count >= settings.max_attachments_per_order:
        raise Conflict(
            "attachment_limit_reached",
            "Достигнут лимит фотографий на заявку",
        )
    data = upload.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    stored_name, content_type, digest, size = save_bytes(data)
    attachment = Attachment(
        order_id=order.id,
        original_name=upload.filename or f"photo{stored_name[-4:]}",
        stored_name=stored_name,
        content_type=content_type,
        size_bytes=size,
        sha256=digest,
        uploaded_by=actor.id,
    )
    db.add(attachment)
    try:
        db.commit()
    except Exception:
        db.rollback()
        delete_file(stored_name)
        raise
    db.refresh(attachment)
    return attachment


def get_attachment(db: Session, attachment_id: int, actor: User) -> Attachment:
    attachment = db.get(Attachment, attachment_id)
    if attachment is None:
        raise NotFound("not_found", "Файл не найден")
    _order(db, attachment.order_id, actor)
    return attachment


def delete_attachment(db: Session, attachment_id: int, actor: User) -> None:
    attachment = get_attachment(db, attachment_id, actor)
    stored_name = attachment.stored_name
    db.delete(attachment)
    db.commit()
    delete_file(stored_name)


def view(attachment: Attachment) -> schemas.AttachmentOut:
    return schemas.AttachmentOut(
        id=attachment.id,
        original_name=attachment.original_name,
        content_type=attachment.content_type,
        size_bytes=attachment.size_bytes,
        uploaded_by=attachment.uploaded_by,
        created_at=attachment.created_at,
    )
