from datetime import datetime
from typing import Optional
from uuid import UUID
from zoneinfo import ZoneInfo
import asyncpg
from fastapi import Depends

from app.core.config import Settings
from app.core.constants import compute_day_of_week
from app.core.database import get_optional_db_pool
from app.core.demo_store import demo_store
from app.core.security import get_settings
from app.routing.provider import MatrixProvider, ResilientMatrixProvider
from app.routing.repository import PostgresRoutingRepository, RoutingRepositoryProtocol
from app.routing.schemas import (
    LineStringGeometry,
    OptimizeRouteRequest,
    OptimizeRouteResponse,
    OrderedStop,
)
from app.routing.solver import solve_optimal_stop_order

ISTANBUL_TZ = ZoneInfo("Europe/Istanbul")


class RouteNeighborhoodNotFoundError(Exception):
    """Raised when neighborhood_id does not exist."""


class RoutingService:
    def __init__(self, repo: RoutingRepositoryProtocol, provider: MatrixProvider) -> None:
        self._repo = repo
        self._provider = provider

    async def optimize_route(self, payload: OptimizeRouteRequest) -> OptimizeRouteResponse:
        if not await self._repo.neighborhood_exists(payload.neighborhood_id):
            raise RouteNeighborhoodNotFoundError("Belirtilen mahalle (neighborhood_id) bulunamadı.")

        effective_dow: Optional[int] = None
        if payload.mode == "historical_prediction":
            effective_dow = (
                payload.day_of_week
                if payload.day_of_week is not None
                else compute_day_of_week(datetime.now(ISTANBUL_TZ))
            )

        # 1. Önbellek kontrolü (plan.md Bölüm 6.1)
        cached = await self._repo.get_cached_route_plan(
            neighborhood_id=payload.neighborhood_id,
            min_fill_level=payload.min_fill_level,
            mode=payload.mode,
            day_of_week=effective_dow,
        )
        if cached is not None and cached.ordered_container_ids:
            by_id = await self._repo.get_containers_by_ids(cached.ordered_container_ids)
            if len(by_id) == len(cached.ordered_container_ids):
                stops = [
                    OrderedStop(
                        order=idx + 1,
                        container_id=cid,
                        code=by_id[cid].code,
                        lat=by_id[cid].lat,
                        lng=by_id[cid].lng,
                        fill_level=by_id[cid].fill_level,
                    )
                    for idx, cid in enumerate(cached.ordered_container_ids)
                ]
                return OptimizeRouteResponse(
                    route_id=cached.id,
                    total_distance_meters=cached.total_distance_meters,
                    estimated_duration_seconds=cached.estimated_duration_seconds,
                    ordered_stops=stops,
                    route_geometry=cached.route_geometry,
                    message="Önbellekten güncel toplama rotası getirildi.",
                )

        # 2. Eşik üstü konteynerleri çek
        if payload.mode == "realtime":
            candidates = await self._repo.get_realtime_candidates(
                neighborhood_id=payload.neighborhood_id,
                min_fill_level=payload.min_fill_level,
            )
        else:
            assert effective_dow is not None
            candidates = await self._repo.get_historical_candidates(
                neighborhood_id=payload.neighborhood_id,
                min_fill_level=payload.min_fill_level,
                day_of_week=effective_dow,
            )

        # 3. Kenar durum: 0 konteyner (plan.md Bölüm 6.2)
        if not candidates:
            return OptimizeRouteResponse(
                route_id=None,
                total_distance_meters=0,
                estimated_duration_seconds=0,
                ordered_stops=[],
                route_geometry=LineStringGeometry(type="LineString", coordinates=[]),
                message="Seçilen eşik seviyesinin üzerinde toplanacak konteyner bulunamadı.",
            )

        start_lng_lat = (payload.start_location.lng, payload.start_location.lat)

        # 4. Kenar durum: Tek konteyner — OR-Tools çalıştırmadan doğrudan Directions (plan.md Bölüm 6.2)
        if len(candidates) == 1:
            only = candidates[0]
            directions = await self._provider.get_directions_linestring(
                [start_lng_lat, (only.lng, only.lat)]
            )
            geometry = LineStringGeometry(type="LineString", coordinates=directions.coordinates)
            route_id = await self._repo.save_route_plan(
                neighborhood_id=payload.neighborhood_id,
                min_fill_level=payload.min_fill_level,
                mode=payload.mode,
                day_of_week=effective_dow,
                ordered_container_ids=[only.container_id],
                total_distance_meters=directions.distance_m,
                estimated_duration_seconds=directions.duration_s,
                route_geometry=geometry,
            )
            msg = (
                "Tek duraklı rota oluşturuldu (ORS anahtarı olmadan tahmini yol mesafesi kullanıldı)."
                if directions.is_fallback
                else "Tek duraklı optimal toplama rotası oluşturuldu."
            )
            return OptimizeRouteResponse(
                route_id=route_id,
                total_distance_meters=directions.distance_m,
                estimated_duration_seconds=directions.duration_s,
                ordered_stops=[
                    OrderedStop(
                        order=1,
                        container_id=only.container_id,
                        code=only.code,
                        lat=only.lat,
                        lng=only.lng,
                        fill_level=only.fill_level,
                    )
                ],
                route_geometry=geometry,
                message=msg,
            )

        # 5. Çoklu konteyner: Mesafe Matrisi + Google OR-Tools + Sokak Geometrisi (plan.md Bölüm 6.3–6.5)
        all_coords_lng_lat = [start_lng_lat] + [(c.lng, c.lat) for c in candidates]
        matrix_res = await self._provider.get_distance_duration_matrix(all_coords_lng_lat)

        ordered_indices = solve_optimal_stop_order(
            distances_m=matrix_res.distances_m,
            fill_levels=[c.fill_level for c in candidates],
        )
        ordered_candidates = [candidates[idx] for idx in ordered_indices]

        ordered_waypoints = [start_lng_lat] + [(c.lng, c.lat) for c in ordered_candidates]
        directions = await self._provider.get_directions_linestring(ordered_waypoints)

        # Directions özeti varsa onu, yoksa matristeki ardışık toplamı kullan
        total_dist = directions.distance_m
        total_dur = directions.duration_s
        if total_dist <= 0:
            prev_node = 0
            for idx in ordered_indices:
                curr_node = idx + 1
                total_dist += matrix_res.distances_m[prev_node][curr_node]
                total_dur += matrix_res.durations_s[prev_node][curr_node]
                prev_node = curr_node

        geometry = LineStringGeometry(type="LineString", coordinates=directions.coordinates)
        ordered_ids = [c.container_id for c in ordered_candidates]

        route_id = await self._repo.save_route_plan(
            neighborhood_id=payload.neighborhood_id,
            min_fill_level=payload.min_fill_level,
            mode=payload.mode,
            day_of_week=effective_dow,
            ordered_container_ids=ordered_ids,
            total_distance_meters=total_dist,
            estimated_duration_seconds=total_dur,
            route_geometry=geometry,
        )

        ordered_stops = [
            OrderedStop(
                order=pos + 1,
                container_id=c.container_id,
                code=c.code,
                lat=c.lat,
                lng=c.lng,
                fill_level=c.fill_level,
            )
            for pos, c in enumerate(ordered_candidates)
        ]

        used_fallback = matrix_res.is_fallback or directions.is_fallback
        msg = (
            f"{len(ordered_stops)} duraklı optimal rota oluşturuldu (ORS anahtarı olmadan tahmini yol mesafesi kullanıldı)."
            if used_fallback
            else f"{len(ordered_stops)} duraklı optimal toplama rotası oluşturuldu."
        )

        return OptimizeRouteResponse(
            route_id=route_id,
            total_distance_meters=total_dist,
            estimated_duration_seconds=total_dur,
            ordered_stops=ordered_stops,
            route_geometry=geometry,
            message=msg,
        )


def get_routing_service(
    pool: Optional[asyncpg.Pool] = Depends(get_optional_db_pool),
    settings: Settings = Depends(get_settings),
) -> RoutingService:
    provider = ResilientMatrixProvider(
        ors_api_key=settings.ors_api_key,
        ors_base_url=settings.ors_base_url,
    )
    repo = demo_store if pool is None else PostgresRoutingRepository(pool)
    return RoutingService(repo, provider)
