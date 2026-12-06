from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.db.enums import DeviceType, Role
from app.db.models.device import Device
from app.db.models.user import User
from app.modules.devices import schemas, service

router = APIRouter(prefix="/devices", tags=["devices"])


def _summary(device: Device, client_name: str) -> schemas.DeviceSummary:
    return schemas.DeviceSummary(
        id=device.id,
        client_id=device.client_id,
        client_name=client_name,
        type=device.type,
        brand=device.brand,
        model=device.model,
        serial_number=device.serial_number,
    )


@router.get("", response_model=schemas.DeviceListResponse)
def list_devices(
    client_id: int | None = None,
    type: DeviceType | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(Role.director, Role.manager)),
) -> schemas.DeviceListResponse:
    items, total = service.list_devices(
        db, client_id, type, search, page, page_size
    )
    return schemas.DeviceListResponse(
        items=[_summary(device, client_name) for device, client_name in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=schemas.DeviceOut, status_code=201)
def create_device(
    payload: schemas.DeviceCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> schemas.DeviceOut:
    return schemas.DeviceOut.model_validate(service.create_device(db, payload, actor))


@router.get("/{device_id}", response_model=schemas.DeviceCardOut)
def get_device(
    device_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> schemas.DeviceCardOut:
    data = service.get_device(db, device_id, user)
    data["orders"] = [
        schemas.DeviceOrderOut.model_validate(order) for order in data["orders"]
    ]
    return schemas.DeviceCardOut.model_validate(data)


@router.patch("/{device_id}", response_model=schemas.DeviceOut)
def update_device(
    device_id: int,
    payload: schemas.DeviceUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> schemas.DeviceOut:
    return schemas.DeviceOut.model_validate(
        service.update_device(db, device_id, payload, actor)
    )
