import asyncio
from pathlib import Path
import sys
import asyncpg

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402


async def run_migrations() -> None:
    settings = Settings()
    dsn = settings.database_url.strip()
    if not dsn:
        print("HATA: backend/.env içinde DATABASE_URL boş.")
        sys.exit(1)

    sql_dir = BACKEND_DIR / "sql"
    schema_sql = (sql_dir / "001_init_schema.sql").read_text(encoding="utf-8")
    seed_sql = (sql_dir / "002_seed_demo.sql").read_text(encoding="utf-8")

    conn = await asyncpg.connect(dsn=dsn, statement_cache_size=0)
    try:
        print("1/3 -> 001_init_schema.sql çalıştırılıyor (PostGIS + 4 Tablo + İndeks + RLS)...")
        await conn.execute(schema_sql)
        print("2/3 -> 002_seed_demo.sql çalıştırılıyor (Örnek mahalle ve konteynerler)...")
        await conn.execute(seed_sql)
        count = await conn.fetchval("SELECT COUNT(*) FROM public.containers")
        print(f"3/3 -> Başarılı! Supabase veritabanı hazır. Toplam konteyner sayısı: {count}")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(run_migrations())
