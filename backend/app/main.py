from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_cached_settings
from app.core.database import db_manager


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
    async def health_check() -> dict[str, str]:
        return {"status": "ok", "service": "eco-route-backend"}

    return application


app = create_app()
