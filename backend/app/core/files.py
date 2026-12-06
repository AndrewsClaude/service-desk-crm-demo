import hashlib
import os
from pathlib import Path
from uuid import uuid4

from app.core.config import get_settings
from app.core.errors import AppError


def _invalid() -> AppError:
    return AppError(
        "invalid_file_type",
        "Поддерживаются JPEG, PNG, WebP",
        status_code=415,
    )


def detect_type(data: bytes) -> tuple[str, str]:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", ".png"
    if (
        len(data) >= 12
        and data[:4] == b"RIFF"
        and data[8:12] == b"WEBP"
    ):
        return "image/webp", ".webp"
    raise _invalid()


def uploads_path() -> Path:
    path = Path(get_settings().uploads_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_bytes(data: bytes) -> tuple[str, str, str, int]:
    content_type, ext = detect_type(data)
    settings = get_settings()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise AppError(
            "file_too_large",
            f"Файл больше {settings.max_upload_mb} МБ",
            status_code=413,
        )
    directory = uploads_path()
    stored_name = f"{uuid4().hex}{ext}"
    target = directory / stored_name
    temporary = directory / f".{stored_name}.tmp"
    temporary.write_bytes(data)
    os.replace(temporary, target)
    return (
        stored_name,
        content_type,
        hashlib.sha256(data).hexdigest(),
        len(data),
    )


def delete_file(stored_name: str) -> None:
    try:
        (uploads_path() / stored_name).unlink(missing_ok=True)
    except OSError:
        pass
