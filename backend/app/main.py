from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import SessionLocal, engine
from app.core.responses import register_exception_handlers, success_response
from app.db_models import Base
from app.modules.alerts.router import router as alerts_router
from app.modules.appointments.router import router as appointments_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.family_access.router import router as family_router
from app.modules.inventory.router import router as inventory_router
from app.modules.matching.router import router as matching_router
from app.modules.patients.router import router as patients_router
from app.modules.providers.router import departments_router, providers_router, specialities_router
from app.modules.queue.router import router as queue_router
from app.modules.resources.router import resources_router, staff_router
from app.modules.users.router import router as users_router
from app.seed import seed_demo_data


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    settings = get_settings()
    if settings.auto_init_demo_db and settings.database_url.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as db:
            seed_demo_data(db)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Medisphere Hospital Management System (v0.1 prototype)",
        lifespan=_lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    @app.get("/health")
    def health():
        return success_response({"status": "ok", "service": settings.app_name})

    prefix = settings.api_v1_prefix

    @app.get(f"{prefix}/health")
    def api_health():
        return success_response({"status": "ok", "service": settings.app_name})

    app.include_router(auth_router, prefix=prefix)
    app.include_router(users_router, prefix=prefix)
    app.include_router(audit_router, prefix=prefix)
    app.include_router(patients_router, prefix=prefix)
    app.include_router(specialities_router, prefix=prefix)
    app.include_router(departments_router, prefix=prefix)
    app.include_router(providers_router, prefix=prefix)
    app.include_router(appointments_router, prefix=prefix)
    app.include_router(matching_router, prefix=prefix)
    app.include_router(queue_router, prefix=prefix)
    app.include_router(resources_router, prefix=prefix)
    app.include_router(staff_router, prefix=prefix)
    app.include_router(inventory_router, prefix=prefix)
    app.include_router(alerts_router, prefix=prefix)
    app.include_router(family_router, prefix=prefix)

    return app


app = create_app()
