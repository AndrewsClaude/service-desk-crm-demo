from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.deps import require_roles
from app.core.errors import NotFound
from app.db.enums import Role
from app.db.models.user import User
from app.modules.attachments import schemas, service

router = APIRouter(tags=["attachments"])


@router.get(
    "/orders/{order_id}/attachments",
    response_model=schemas.AttachmentListResponse,
)
def list_attachments(
    order_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager, Role.master)),
) -> schemas.AttachmentListResponse:
    rows = service.list_attachments(db, order_id, actor)
    return schemas.AttachmentListResponse(
        items=[service.view(row) for row in rows]
    )


@router.post(
    "/orders/{order_id}/attachments",
    response_model=schemas.AttachmentOut,
    status_code=201,
)
def upload_attachment(
    order_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager, Role.master)),
) -> schemas.AttachmentOut:
    return service.view(service.save_upload(db, order_id, file, actor))


@router.get("/attachments/{attachment_id}/file")
def get_file(
    attachment_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager, Role.master)),
) -> Response:
    attachment = service.get_attachment(db, attachment_id, actor)
    path = Path(get_settings().uploads_dir) / attachment.stored_name
    if not path.is_file():
        raise NotFound("not_found", "Файл не найден")
    disposition = f"inline; filename*=UTF-8''{quote(attachment.original_name)}"
    return Response(
        content=path.read_bytes(),
        media_type=attachment.content_type,
        headers={
            "Content-Disposition": disposition,
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.delete("/attachments/{attachment_id}", status_code=204)
def delete_attachment(
    attachment_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> Response:
    service.delete_attachment(db, attachment_id, actor)
    return Response(status_code=204)
