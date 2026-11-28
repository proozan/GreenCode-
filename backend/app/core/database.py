from typing import Optional
import asyncpg
from fastapi import Depends, HTTPException, status

from app.core.config import Settings
from app.core.security import get_settings


class DatabaseManager:
    """Async PostgreSQL / PostGIS connection pool manager (Supabase pooler compatible)."""

    def __init__(self) -> None:
        self._pool: Optional[asyncpg.Pool] = None

    async def connect(self, database_url: str) -> asyncpg.Pool:
        if self._pool is None:
            # statement_cache_size=0 prevents DuplicatePreparedStatementError on Supabase PgBouncer (port 6543)
            self._pool = await asyncpg.create_pool(
                dsn=database_url,
                min_size=1,
                max_size=10,
                statement_cache_size=0,
            )
        return self._pool

    async def disconnect(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    @property
    def pool(self) -> Optional[asyncpg.Pool]:
        return self._pool


db_manager = DatabaseManager()


async def get_optional_db_pool(
    settings: Settings = Depends(get_settings),
) -> Optional[asyncpg.Pool]:
    if db_manager.pool is not None:
        return db_manager.pool
    dsn = settings.database_url.strip()
    if dsn:
        return await db_manager.connect(dsn)
    if settings.app_env.lower() == "production":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DATABASE_URL yapılandırılmamış. Lütfen ortam değişkenlerini kontrol edin.",
        )
    return None
