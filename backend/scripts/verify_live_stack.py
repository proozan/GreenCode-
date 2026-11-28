"""
Live end-to-end verification script against REAL Supabase PostgreSQL + PostGIS
and REAL HeiGIT OpenRouteService API + Google OR-Tools.
"""
import asyncio
from pathlib import Path
import sys
from uuid import UUID
import asyncpg

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.containers.repository import PostgresContainerRepository  # noqa: E402
from app.containers.service import ContainerService  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.measurements.repository import PostgresMeasurementRepository  # noqa: E402
from app.measurements.schemas import CreateMeasurementRequest  # noqa: E402
from app.measurements.service import MeasurementService  # noqa: E402
from app.reports.repository import PostgresReportRepository  # noqa: E402
from app.reports.service import ReportService  # noqa: E402
from app.routing.provider import ResilientMatrixProvider  # noqa: E402
from app.routing.repository import PostgresRoutingRepository  # noqa: E402
from app.routing.schemas import OptimizeRouteRequest, StartLocation  # noqa: E402
from app.routing.service import RoutingService  # noqa: E402

NEIGHBORHOOD_ID = UUID("11111111-1111-1111-1111-111111111111")
IAU_T_BLOK_START = StartLocation(lat=40.99175, lng=28.79750)


async def verify_live_stack() -> None:
    settings = Settings()
    assert settings.database_url.strip(), "DATABASE_URL boş!"
    assert settings.ors_api_key.strip(), "ORS_API_KEY boş!"

    pool = await asyncpg.create_pool(
        dsn=settings.database_url,
        min_size=1,
        max_size=5,
        statement_cache_size=0,
    )
    try:
        container_svc = ContainerService(PostgresContainerRepository(pool))
        measurement_svc = MeasurementService(PostgresMeasurementRepository(pool))
        report_svc = ReportService(PostgresReportRepository(pool))
        provider = ResilientMatrixProvider(settings.ors_api_key, settings.ors_base_url)
        routing_svc = RoutingService(PostgresRoutingRepository(pool), provider)

        # 1. GET /containers (neighborhood + PostGIS bbox)
        by_nb = await container_svc.list_containers(neighborhood_id=NEIGHBORHOOD_ID)
        by_bbox = await container_svc.list_containers(
            min_lat=40.984, min_lng=28.785, max_lat=41.000, max_lng=28.810
        )
        assert len(by_nb.containers) == 10, f"Beklenen 10 konteyner, gelen {len(by_nb.containers)}"
        assert len(by_bbox.containers) == 10, f"BBox beklenen 10, gelen {len(by_bbox.containers)}"
        print(f"[OK] 1/5 GET /containers -> {len(by_nb.containers)} İAÜ T Blok konteyneri (PostGIS BBox doğrulandı)")

        # 2. GET /reports/neighborhood/{id}?months=6
        rep6 = await report_svc.get_neighborhood_report(neighborhood_id=NEIGHBORHOOD_ID, months=6)
        assert len(rep6.daily_trends) == 7
        assert all(d.avg_fill_level > 0 for d in rep6.daily_trends), f"Bazı günler boş: {rep6.daily_trends}"
        assert len(rep6.top_critical_containers) >= 5
        print(
            f"[OK] 2/5 GET /reports (6 ay) -> 7/7 gün dolu, en kritik: "
            f"{rep6.top_critical_containers[0].code} (ort={rep6.top_critical_containers[0].avg_fill_level})"
        )

        # 3. POST /routes/optimize (realtime) -> Gerçek ORS + OR-Tools + route_plans cache kaydı
        req_rt = OptimizeRouteRequest(
            neighborhood_id=NEIGHBORHOOD_ID,
            min_fill_level=4,
            mode="realtime",
            start_location=IAU_T_BLOK_START,
        )
        route1 = await routing_svc.optimize_route(req_rt)
        assert route1.route_id is not None
        assert len(route1.ordered_stops) >= 4
        assert len(route1.route_geometry.coordinates) > 10, "Gerçek sokak çizgisi dönmedi!"
        assert "tahmini" not in route1.message.lower(), f"ORS fallback çalıştı: {route1.message}"
        print(
            f"[OK] 3/5 POST /routes/optimize (realtime) -> {len(route1.ordered_stops)} durak, "
            f"{route1.total_distance_meters}m, {route1.estimated_duration_seconds}sn, "
            f"{len(route1.route_geometry.coordinates)} sokak noktası (Gerçek ORS)"
        )

        # 4. İkinci çağrı eski rotayı anlık silip taze rota oluşturmalı (tabloda yalnızca 1 kayıt kalır)
        route1_fresh = await routing_svc.optimize_route(req_rt)
        assert route1_fresh.route_id is not None and route1_fresh.route_id != route1.route_id
        async with pool.acquire() as conn:
            plan_count = await conn.fetchval(
                "SELECT COUNT(*) FROM public.route_plans WHERE neighborhood_id = $1",
                NEIGHBORHOOD_ID,
            )
        assert plan_count == 1, f"Eski rota silinmemiş! Kayıt sayısı: {plan_count}"
        print(f"[OK] 4/5 Eski rota anlık silindi ve yeni rota yazıldı (route_id={route1_fresh.route_id}, toplam kayıt=1)")

        # 5. POST /routes/optimize (historical_prediction, Pazartesi=1)
        req_hist = OptimizeRouteRequest(
            neighborhood_id=NEIGHBORHOOD_ID,
            min_fill_level=4,
            mode="historical_prediction",
            day_of_week=1,
            start_location=IAU_T_BLOK_START,
        )
        route_hist = await routing_svc.optimize_route(req_hist)
        assert len(route_hist.ordered_stops) >= 3
        print(
            f"[OK] 5/5 POST /routes/optimize (6 aylık Pazartesi tahmini) -> "
            f"{len(route_hist.ordered_stops)} durak, {route_hist.total_distance_meters}m"
        )

        # 6. POST /measurements + cache temizliği + test kaydını geri temizleme
        target_cid = by_nb.containers[0].id
        saved, nid = await measurement_svc.record_measurement(
            CreateMeasurementRequest(
                container_id=target_cid,
                fill_level=5,
                status_label="critical",
                note="__live_smoke_test__",
            ),
            raw_user_id="anonymous",
        )
        await measurement_svc.invalidate_neighborhood_route_cache(nid)
        async with pool.acquire() as conn:
            remaining_cache = await conn.fetchval(
                "SELECT COUNT(*) FROM public.route_plans WHERE neighborhood_id = $1",
                NEIGHBORHOOD_ID,
            )
            await conn.execute("DELETE FROM public.fill_logs WHERE id = $1", saved.id)
        assert remaining_cache == 0, "Önbellek temizlenmedi!"
        print("[OK] 6/6 POST /measurements + route_plans önbellek temizliği canlı Supabase'de doğrulandı!")
        print("\n=== TÜM CANLI SİSTEM DOĞRULAMALARI %100 BAŞARILI ===")
    finally:
        await pool.close()


if __name__ == "__main__":
    asyncio.run(verify_live_stack())
