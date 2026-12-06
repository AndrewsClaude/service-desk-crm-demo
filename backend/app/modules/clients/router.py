from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.db.enums import Role
from app.db.models.user import User
from app.modules.clients import schemas, service
from app.modules.clients.phones import normalize_phone
from app.modules.devices import service as devices_service

router = APIRouter(prefix="/clients", tags=["clients"])


@router.get("", response_model=schemas.ClientListResponse)
def list_clients(
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(Role.director, Role.manager)),
) -> schemas.ClientListResponse:
    rows, total = service.list_clients(db, search, page, page_size)
    return schemas.ClientListResponse(
        items=[
            schemas.ClientListItem(
                **schemas.ClientOut.model_validate(client).model_dump(),
                orders_count=count,
            )
            for client, count in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/check-duplicate", response_model=schemas.ClientDuplicateResponse)
def check_duplicate(
    phone: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(Role.director, Role.manager)),
) -> schemas.ClientDuplicateResponse:
    duplicate, matches = service.check_duplicate(db, phone)
    return schemas.ClientDuplicateResponse(
        duplicate=duplicate,
        clients=[schemas.ClientDuplicateMatch.model_validate(item) for item in matches],
    )


@router.post("", response_model=schemas.ClientListItem, status_code=201)
def create_client(
    payload: schemas.ClientCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> schemas.ClientListItem:
    client = service.create_client(db, payload, actor)
    return schemas.ClientListItem(
        **schemas.ClientOut.model_validate(client).model_dump(), orders_count=0
    )


@router.get("/{client_id}", response_model=schemas.ClientCardOut)
def get_client(
    client_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> schemas.ClientCardOut:
    data = service.get_client(db, client_id, user)
    data["devices"] = [
        schemas.ClientDeviceOut.model_validate(device) for device in data["devices"]
    ]
    data["orders"] = [
        schemas.ClientOrderOut.model_validate(order) for order in data["orders"]
    ]
    return schemas.ClientCardOut.model_validate(data)


@router.patch("/{client_id}", response_model=schemas.ClientListItem)
def update_client(
    client_id: int,
    payload: schemas.ClientUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(Role.director, Role.manager)),
) -> schemas.ClientListItem:
    client = service.update_client(db, client_id, payload, actor)
    return schemas.ClientListItem(
        **schemas.ClientOut.model_validate(client).model_dump(),
        orders_count=service.orders_count(db, client.id),
    )


@router.get("/{client_id}/devices", response_model=schemas.ClientDeviceListResponse)
def list_client_devices(
    client_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(Role.director, Role.manager)),
) -> schemas.ClientDeviceListResponse:
    devices = devices_service.list_client_devices(db, client_id)
    return schemas.ClientDeviceListResponse(
        items=[schemas.ClientDeviceOut.model_validate(device) for device in devices]
    )
