from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID, uuid4
import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import get_settings
from app.main import create_app
from app.routing.provider import (
    DirectionsResult,
    MatrixResult,
    ResilientMatrixProvider,
)
from app.routing.schemas import CandidateContainer, CachedRoutePlan, LineStringGeometry
from app.routing.service import RoutingService, get_routing_service


TEST_SECRET = "super-secret-supabase-jwt-key-at-least-32-bytes"
NEIGHBORHOOD_ID = UUID("11111111-1111-1111-1111-111111111111")
C1_ID = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1")
C2_ID = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2")
C3_ID = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3")


def _auth_header() -> dict[str, str]:
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": "88888888-4444-4444-4444-121212121212",
            "role": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        TEST_SECRET,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


class FakeMatrixProvider:
    def __init__(self, matrix: Optional[list[list[int]]] = None) -> None:
        self.matrix_calls = 0
        self.directions_calls = 0
        self._custom_matrix = matrix

    async def get_distance_duration_matrix(
        self, coords_lng_lat: list[tuple[float, float]]
    ) -> MatrixResult:
        self.matrix_calls += 1
        n = len(coords_lng_lat)
        if self._custom_matrix is not None:
            dists = self._custom_matrix
        else:
            dists = [[0 if i == j else 500 for j in range(n)] for i in range(n)]
        durs = [[int(dists[i][j] / 8) for j in range(n)] for i in range(n)]
        return MatrixResult(distances_m=dists, durations_s=durs, is_fallback=False)

    async def get_directions_linestring(
        self, coords_lng_lat: list[tuple[float, float]]
    ) -> DirectionsResult:
        self.directions_calls += 1
        coords = [[lng, lat] for lng, lat in coords_lng_lat]
        dist = 400 * (len(coords_lng_lat) - 1)
        dur = 60 * (len(coords_lng_lat) - 1)
        return DirectionsResult(
            coordinates=coords,
            distance_m=dist,
            duration_s=dur,
            is_fallback=False,
        )


class InMemoryRoutingRepo:
    def __init__(
        self,
        realtime_candidates: Optional[list[CandidateContainer]] = None,
        historical_candidates: Optional[list[CandidateContainer]] = None,
    ) -> None:
        self.neighborhoods = {NEIGHBORHOOD_ID}
        self.realtime_candidates = realtime_candidates or []
        self.historical_candidates = historical_candidates or []
        self.cached_plans: list[CachedRoutePlan] = []
        self.containers_by_id: dict[UUID, CandidateContainer] = {
            c.container_id: c
            for c in (self.realtime_candidates + self.historical_candidates)
        }

    async def neighborhood_exists(self, neighborhood_id: UUID) -> bool:
        return neighborhood_id in self.neighborhoods

    async def get_cached_route_plan(
        self,
        neighborhood_id: UUID,
        min_fill_level: int,
        mode: str,
        day_of_week: Optional[int],
    ) -> Optional[CachedRoutePlan]:
        for plan in reversed(self.cached_plans):
            if (
                plan.neighborhood_id == neighborhood_id
                and plan.min_fill_level == min_fill_level
                and plan.mode == mode
                and plan.day_of_week == day_of_week
            ):
                return plan
        return None

    async def clear_route_plans_for_neighborhood(self, neighborhood_id: UUID) -> None:
        self.cached_plans = [p for p in self.cached_plans if p.neighborhood_id != neighborhood_id]

    async def save_route_plan(
        self,
        neighborhood_id: UUID,
        min_fill_level: int,
        mode: str,
        day_of_week: Optional[int],
        ordered_container_ids: list[UUID],
        total_distance_meters: int,
        estimated_duration_seconds: int,
        route_geometry: LineStringGeometry,
    ) -> UUID:
        plan_id = uuid4()
        self.cached_plans.append(
            CachedRoutePlan(
                id=plan_id,
                neighborhood_id=neighborhood_id,
                min_fill_level=min_fill_level,
                mode=mode,  # type: ignore[arg-type]
                day_of_week=day_of_week,
                ordered_container_ids=ordered_container_ids,
                total_distance_meters=total_distance_meters,
                estimated_duration_seconds=estimated_duration_seconds,
                route_geometry=route_geometry,
            )
        )
        return plan_id

    async def get_realtime_candidates(
        self, neighborhood_id: UUID, min_fill_level: int
    ) -> list[CandidateContainer]:
        return [c for c in self.realtime_candidates if c.fill_level >= min_fill_level]

    async def get_historical_candidates(
        self, neighborhood_id: UUID, min_fill_level: int, day_of_week: int
    ) -> list[CandidateContainer]:
        return [c for c in self.historical_candidates if c.fill_level >= min_fill_level]

    async def get_containers_by_ids(
        self, container_ids: list[UUID]
    ) -> dict[UUID, CandidateContainer]:
        return {cid: self.containers_by_id[cid] for cid in container_ids if cid in self.containers_by_id}


def _build_client(repo: InMemoryRoutingRepo, provider: object) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        supabase_url="https://wujrzqnsyuhtxyzqlnma.supabase.co",
        supabase_jwt_secret=TEST_SECRET,
        auth_required=True,
    )
    app.dependency_overrides[get_routing_service] = lambda: RoutingService(repo, provider)  # type: ignore[arg-type]
    return TestClient(app)


def test_optimize_zero_containers_returns_empty_route_without_calling_provider():
    repo = InMemoryRoutingRepo(realtime_candidates=[])
    provider = FakeMatrixProvider()
    client = _build_client(repo, provider)

    res = client.post(
        "/api/v1/routes/optimize",
        headers=_auth_header(),
        json={
            "neighborhood_id": str(NEIGHBORHOOD_ID),
            "min_fill_level": 4,
            "mode": "realtime",
            "day_of_week": None,
            "start_location": {"lat": 40.9900, "lng": 29.0200},
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ordered_stops"] == []
    assert body["total_distance_meters"] == 0
    assert body["estimated_duration_seconds"] == 0
    assert body["route_geometry"] == {"type": "LineString", "coordinates": []}
    assert provider.matrix_calls == 0
    assert provider.directions_calls == 0


def test_optimize_single_container_skips_ortools_matrix_and_uses_directions():
    c1 = CandidateContainer(
        container_id=C1_ID, code="KDK-001", lat=40.9862, lng=29.0255, fill_level=5
    )
    repo = InMemoryRoutingRepo(realtime_candidates=[c1])
    provider = FakeMatrixProvider()
    client = _build_client(repo, provider)

    res = client.post(
        "/api/v1/routes/optimize",
        headers=_auth_header(),
        json={
            "neighborhood_id": str(NEIGHBORHOOD_ID),
            "min_fill_level": 4,
            "mode": "realtime",
            "start_location": {"lat": 40.9900, "lng": 29.0200},
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert provider.matrix_calls == 0
    assert provider.directions_calls == 1
    assert len(body["ordered_stops"]) == 1
    assert body["ordered_stops"][0] == {
        "order": 1,
        "container_id": str(C1_ID),
        "code": "KDK-001",
        "lat": 40.9862,
        "lng": 29.0255,
        "fill_level": 5,
    }
    # GeoJSON [lng, lat] sırasını doğrula
    assert body["route_geometry"]["type"] == "LineString"
    assert body["route_geometry"]["coordinates"] == [
        [29.0200, 40.9900],
        [29.0255, 40.9862],
    ]


def test_optimize_multiple_containers_prioritizes_critical_and_serves_second_call_from_cache():
    # İki konteyner başlangıca eşit mesafede (500m): C1=Riskli(4), C2=Kritik(5).
    # OR-Tools kritik (fill_level==5) durağı ÖNCE ziyaret etmeli!
    c1 = CandidateContainer(
        container_id=C1_ID, code="KDK-001", lat=40.9862, lng=29.0255, fill_level=4
    )
    c2 = CandidateContainer(
        container_id=C2_ID, code="KDK-002", lat=40.9845, lng=29.0281, fill_level=5
    )
    # 0=Start, 1=C1(lvl 4), 2=C2(lvl 5) -> simetrik 500m üçgen
    sym_matrix = [
        [0, 500, 500],
        [500, 0, 500],
        [500, 500, 0],
    ]
    repo = InMemoryRoutingRepo(realtime_candidates=[c1, c2])
    provider = FakeMatrixProvider(matrix=sym_matrix)
    client = _build_client(repo, provider)

    payload = {
        "neighborhood_id": str(NEIGHBORHOOD_ID),
        "min_fill_level": 4,
        "mode": "realtime",
        "start_location": {"lat": 40.9900, "lng": 29.0200},
    }

    res1 = client.post("/api/v1/routes/optimize", headers=_auth_header(), json=payload)
    assert res1.status_code == 200
    body1 = res1.json()
    assert [s["code"] for s in body1["ordered_stops"]] == ["KDK-002", "KDK-001"]
    assert [s["order"] for s in body1["ordered_stops"]] == [1, 2]
    assert provider.matrix_calls == 1
    assert provider.directions_calls == 1

    # İkinci çağrı eski rotayı anlık silip taze rota oluşturmalı (tabloda yalnızca 1 güncel rota kalır)
    res2 = client.post("/api/v1/routes/optimize", headers=_auth_header(), json=payload)
    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["route_id"] != body1["route_id"]
    assert len(repo.cached_plans) == 1
    assert [s["code"] for s in body2["ordered_stops"]] == ["KDK-002", "KDK-001"]
    assert provider.matrix_calls == 2
    assert provider.directions_calls == 2


def test_resilient_haversine_fallback_works_without_ors_api_key():
    c1 = CandidateContainer(
        container_id=C1_ID, code="KDK-001", lat=40.9862, lng=29.0255, fill_level=4
    )
    c2 = CandidateContainer(
        container_id=C2_ID, code="KDK-002", lat=40.9819, lng=29.0304, fill_level=5
    )
    repo = InMemoryRoutingRepo(historical_candidates=[c1, c2])
    fallback_provider = ResilientMatrixProvider(ors_api_key="", ors_base_url="https://api.openrouteservice.org")
    client = _build_client(repo, fallback_provider)

    res = client.post(
        "/api/v1/routes/optimize",
        headers=_auth_header(),
        json={
            "neighborhood_id": str(NEIGHBORHOOD_ID),
            "min_fill_level": 4,
            "mode": "historical_prediction",
            "day_of_week": 1,
            "start_location": {"lat": 40.9880, "lng": 29.0230},
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total_distance_meters"] > 0
    assert body["estimated_duration_seconds"] > 0
    assert len(body["ordered_stops"]) == 2
    assert len(body["route_geometry"]["coordinates"]) == 3

    # Unknown neighborhood -> 404
    res_404 = client.post(
        "/api/v1/routes/optimize",
        headers=_auth_header(),
        json={
            "neighborhood_id": "99999999-9999-9999-9999-999999999999",
            "min_fill_level": 4,
            "mode": "realtime",
            "start_location": {"lat": 40.9880, "lng": 29.0230},
        },
    )
    assert res_404.status_code == 404
