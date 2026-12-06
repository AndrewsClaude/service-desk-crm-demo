from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import router
from app.core.config import get_settings
from app.core.errors import AppError
from app.modules.attachments.router import router as attachments_router
from app.modules.analytics.router import router as analytics_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.clients.router import router as clients_router
from app.modules.devices.router import router as devices_router
from app.modules.documents.router import router as documents_router
from app.modules.estimates.router import router as estimates_router
from app.modules.finance.router import router as finance_router
from app.modules.inventory.order_parts import router as order_parts_router
from app.modules.inventory.router import router as inventory_router
from app.modules.inventory.stock import stock_router
from app.modules.orders.diagnostics.router import router as diagnostics_router
from app.modules.orders.router import router as orders_router
from app.modules.orders.works.router import router as works_router
from app.modules.users.router import router as users_router


def csrf_rejected() -> JSONResponse:
    return JSONResponse(
        status_code=403,
        content={
            "error": {
                "code": "csrf_rejected",
                "message": "Запрос отклонён защитой от CSRF",
                "details": [],
            }
        },
    )


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="ServiceDesk CRM API", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def csrf_guard(request: Request, call_next):
        mutating = request.method in {"POST", "PUT", "PATCH", "DELETE"}
        if mutating and request.url.path.startswith("/api/"):
            if request.headers.get("x-requested-with") != "XMLHttpRequest":
                return csrf_rejected()
            if request.headers.get("content-length", "0") != "0":
                content_type = request.headers.get("content-type", "")
                if not content_type.startswith(("application/json", "multipart/form-data")):
                    return csrf_rejected()
        return await call_next(request)

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details if exc.details is not None else [],
                }
            },
        )

    app.include_router(router, prefix="/api")
    app.include_router(auth_router, prefix="/api")
    app.include_router(users_router, prefix="/api")
    app.include_router(analytics_router, prefix="/api")
    app.include_router(audit_router, prefix="/api")
    app.include_router(clients_router, prefix="/api")
    app.include_router(devices_router, prefix="/api")
    app.include_router(orders_router, prefix="/api")
    app.include_router(diagnostics_router, prefix="/api")
    app.include_router(works_router, prefix="/api")
    app.include_router(inventory_router, prefix="/api")
    app.include_router(stock_router, prefix="/api")
    app.include_router(order_parts_router, prefix="/api")
    app.include_router(estimates_router, prefix="/api")
    app.include_router(finance_router, prefix="/api")
    app.include_router(attachments_router, prefix="/api")
    app.include_router(documents_router, prefix="/api")
    return app


app = create_app()
