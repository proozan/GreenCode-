from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.containers.router import router as containers_router
from app.core.config import Settings, get_cached_settings
from app.core.database import db_manager
from app.core.security import get_settings
from app.measurements.router import router as measurements_router
from app.reports.router import router as reports_router
from app.routing.router import router as routing_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    await db_manager.disconnect()


def create_app() -> FastAPI:
    settings = get_cached_settings()
    origins = settings.cors_origin_list

    application = FastAPI(
        title="ECO_ROUTE Backend API",
        description="Akıllı Atık Takip ve Rota Optimizasyonu REST API (FastAPI + PostGIS + OR-Tools)",
        version="1.0.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=(origins != ["*"]),
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/health", tags=["system"])
    async def health_check(
        current_settings: Settings = Depends(get_settings),
    ) -> dict[str, str]:
        storage = "postgres" if current_settings.database_url.strip() else "in_memory_demo"
        return {
            "status": "ok",
            "service": "eco-route-backend",
            "storage": storage,
        }

    application.include_router(containers_router)
    application.include_router(measurements_router)
    application.include_router(reports_router)
    application.include_router(routing_router)

    return application


app = create_app()
