from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4
from fastapi.testclient import TestClient

from app.containers.schemas import ContainerItem
from app.containers.service import ContainerService, get_container_service
from app.core.config import Settings
from app.core.security import get_settings
from app.main import create_app
from app.measurements.schemas import MeasurementResponse
from app.measurements.service import MeasurementService, get_measurement_service
from app.reports.schemas import CriticalContainerStat
from app.reports.service import ReportService, get_report_service
from app.routing.provider import ResilientMatrixProvider
from app.routing.schemas import CachedRoutePlan, CandidateContainer, LineStringGeometry
from app.routing.service import RoutingService, get_routing_service


NEIGHBORHOOD_ID = UUID("11111111-1111-1111-1111-111111111111")


class UnifiedInMemoryBackendStore:
    """Shared in-memory database simulating PostgreSQL + PostGIS tables across all 4 modules."""

    def __init__(self) -> None:
        self.neighborhoods = {NEIGHBORHOOD_ID}
        self.containers: dict[UUID, dict] = {}
        self.fill_logs: list[dict] = []
        self.route_plans: list[CachedRoutePlan] = []

    # --- ContainerRepositoryProtocol ---
    async def list_containers(
        self,
        neighborhood_id: Optional[UUID] = None,
        bbox: Optional[tuple[float, float, float, float]] = None,
    ) -> list[ContainerItem]:
        items: list[ContainerItem] = []
        for cid, c in self.containers.items():
            if neighborhood_id and c["neighborhood_id"] != neighborhood_id:
                continue
            logs = [fl for fl in self.fill_logs if fl["container_id"] == cid]
            last = logs[-1] if logs else None
            items.append(
                ContainerItem(
                    id=cid,
                    neighborhood_id=c["neighborhood_id"],
                    code=c["code"],
                    lat=c["lat"],
                    lng=c["lng"],
                    capacity_liters=c["capacity_liters"],
                    last_fill_level=last["fill_level"] if last else None,
                    last_status_label=last["status_label"] if last else None,
                    last_measured_at=last["measured_at"] if last else None,
                )
            )
        return items

    async def create_container(
        self,
        neighborhood_id: UUID,
        code: str,
        lat: float,
        lng: float,
        capacity_liters: int,
    ) -> ContainerItem:
        cid = uuid4()
        self.containers[cid] = {
            "id": cid,
            "neighborhood_id": neighborhood_id,
            "code": code,
            "lat": lat,
            "lng": lng,
            "capacity_liters": capacity_liters,
        }
        return ContainerItem(
            id=cid,
            neighborhood_id=neighborhood_id,
            code=code,
            lat=lat,
            lng=lng,
            capacity_liters=capacity_liters,
        )

    # --- MeasurementRepositoryProtocol ---
    async def get_container_neighborhood_id(self, container_id: UUID) -> Optional[UUID]:
        c = self.containers.get(container_id)
        return c["neighborhood_id"] if c else None

    async def insert_fill_log(
        self,
        container_id: UUID,
        user_id: Optional[UUID],
        fill_level: int,
        status_label: str,
        note: Optional[str],
        measured_at: datetime,
        day_of_week: int,
    ) -> MeasurementResponse:
        log_id = uuid4()
        self.fill_logs.append(
            {
                "id": log_id,
                "container_id": container_id,
                "user_id": user_id,
                "fill_level": fill_level,
                "status_label": status_label,
                "note": note,
                "measured_at": measured_at,
                "day_of_week": day_of_week,
            }
        )
        return MeasurementResponse(
            id=log_id,
            container_id=container_id,
            fill_level=fill_level,
            status_label=status_label,  # type: ignore[arg-type]
            day_of_week=day_of_week,
            measured_at=measured_at,
        )

    async def clear_route_cache_for_neighborhood(self, neighborhood_id: UUID) -> None:
        self.route_plans = [p for p in self.route_plans if p.neighborhood_id != neighborhood_id]

    async def clear_route_plans_for_neighborhood(self, neighborhood_id: UUID) -> None:
        self.route_plans = [p for p in self.route_plans if p.neighborhood_id != neighborhood_id]

    # --- ReportRepositoryProtocol & RoutingRepositoryProtocol ---
    async def neighborhood_exists(self, neighborhood_id: UUID) -> bool:
        return neighborhood_id in self.neighborhoods

    async def fetch_daily_trends(
        self,
        neighborhood_id: UUID,
        months: int,
        day_of_week: Optional[int] = None,
    ) -> list[tuple[int, float, int]]:
        by_day: dict[int, list[int]] = {}
        for fl in self.fill_logs:
            c = self.containers[fl["container_id"]]
            if c["neighborhood_id"] != neighborhood_id:
                continue
            if day_of_week is not None and fl["day_of_week"] != day_of_week:
                continue
            by_day.setdefault(fl["day_of_week"], []).append(fl["fill_level"])
        return [
            (dow, round(sum(lvls) / len(lvls), 2), sum(1 for x in lvls if x >= 4))
            for dow, lvls in sorted(by_day.items())
        ]

    async def fetch_top_critical_containers(
        self,
        neighborhood_id: UUID,
        months: int,
        day_of_week: Optional[int] = None,
        limit: int = 10,
    ) -> list[CriticalContainerStat]:
        grouped: dict[UUID, list[int]] = {}
        for fl in self.fill_logs:
            c = self.containers[fl["container_id"]]
            if c["neighborhood_id"] != neighborhood_id:
                continue
            grouped.setdefault(fl["container_id"], []).append(fl["fill_level"])
        out: list[CriticalContainerStat] = []
        for cid, lvls in grouped.items():
            rc = sum(1 for x in lvls if x >= 4)
            if rc > 0:
                out.append(
                    CriticalContainerStat(
                        container_id=cid,
                        code=self.containers[cid]["code"],
                        avg_fill_level=round(sum(lvls) / len(lvls), 2),
                        risky_critical_count=rc,
                    )
                )
        out.sort(key=lambda s: (-s.avg_fill_level, -s.risky_critical_count))
        return out[:limit]

    async def get_cached_route_plan(
        self,
        neighborhood_id: UUID,
        min_fill_level: int,
        mode: str,
        day_of_week: Optional[int],
    ) -> Optional[CachedRoutePlan]:
        for p in reversed(self.route_plans):
            if (
                p.neighborhood_id == neighborhood_id
                and p.min_fill_level == min_fill_level
                and p.mode == mode
                and p.day_of_week == day_of_week
            ):
                return p
        return None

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
        pid = uuid4()
        self.route_plans.append(
            CachedRoutePlan(
                id=pid,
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
        return pid

    async def get_realtime_candidates(
        self, neighborhood_id: UUID, min_fill_level: int
    ) -> list[CandidateContainer]:
        res: list[CandidateContainer] = []
        for cid, c in self.containers.items():
            if c["neighborhood_id"] != neighborhood_id:
                continue
            logs = [fl for fl in self.fill_logs if fl["container_id"] == cid]
            if logs and logs[-1]["fill_level"] >= min_fill_level:
                res.append(
                    CandidateContainer(
                        container_id=cid,
                        code=c["code"],
                        lat=c["lat"],
                        lng=c["lng"],
                        fill_level=logs[-1]["fill_level"],
                    )
                )
        return res

    async def get_historical_candidates(
        self, neighborhood_id: UUID, min_fill_level: int, day_of_week: int
    ) -> list[CandidateContainer]:
        return []

    async def get_containers_by_ids(
        self, container_ids: list[UUID]
    ) -> dict[UUID, CandidateContainer]:
        out: dict[UUID, CandidateContainer] = {}
        for cid in container_ids:
            c = self.containers[cid]
            logs = [fl for fl in self.fill_logs if fl["container_id"] == cid]
            lvl = logs[-1]["fill_level"] if logs else 4
            out[cid] = CandidateContainer(
                container_id=cid,
                code=c["code"],
                lat=c["lat"],
                lng=c["lng"],
                fill_level=lvl,
            )
        return out


def test_full_eco_route_lifecycle_containers_measurements_reports_and_cache_invalidation():
    store = UnifiedInMemoryBackendStore()
    provider = ResilientMatrixProvider(ors_api_key="", ors_base_url="https://api.openrouteservice.org")

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(auth_required=False)
    app.dependency_overrides[get_container_service] = lambda: ContainerService(store)
    app.dependency_overrides[get_measurement_service] = lambda: MeasurementService(store)
    app.dependency_overrides[get_report_service] = lambda: ReportService(store)
    app.dependency_overrides[get_routing_service] = lambda: RoutingService(store, provider)

    client = TestClient(app)

    # 1. Hazır (önceden tanımlı) konteynerler
    c1_id = uuid4()
    c2_id = uuid4()
    store.containers[c1_id] = {
        "id": c1_id,
        "neighborhood_id": NEIGHBORHOOD_ID,
        "code": "IAU-T01",
        "lat": 40.99175,
        "lng": 28.79750,
        "capacity_liters": 800,
    }
    store.containers[c2_id] = {
        "id": c2_id,
        "neighborhood_id": NEIGHBORHOOD_ID,
        "code": "IAU-T02",
        "lat": 40.99210,
        "lng": 28.79825,
        "capacity_liters": 800,
    }

    # 2. Durum bildirimi yap (IAU-T01 -> Riskli(4), IAU-T02 -> Kritik(5))
    m1 = client.post(
        "/api/v1/measurements",
        json={"container_id": str(c1_id), "fill_level": 4, "status_label": "risky"},
    )
    m2 = client.post(
        "/api/v1/measurements",
        json={"container_id": str(c2_id), "fill_level": 5, "status_label": "critical"},
    )
    assert m1.status_code == 201 and m2.status_code == 201

    # 3. Konteyner listesinde son dolulukları doğrula
    listed = client.get(f"/api/v1/containers?neighborhood_id={NEIGHBORHOOD_ID}").json()["containers"]
    assert len(listed) == 2
    assert {item["code"]: item["last_status_label"] for item in listed} == {
        "IAU-T01": "risky",
        "IAU-T02": "critical",
    }

    # 4. 6 aylık raporda kritik konteynerleri doğrula
    report = client.get(f"/api/v1/reports/neighborhood/{NEIGHBORHOOD_ID}?months=6").json()
    assert [x["code"] for x in report["top_critical_containers"]] == ["IAU-T02", "IAU-T01"]

    # 5. Rota oluştur -> 2 durak ve önbelleğe alındı
    route1 = client.post(
        "/api/v1/routes/optimize",
        json={
            "neighborhood_id": str(NEIGHBORHOOD_ID),
            "min_fill_level": 4,
            "mode": "realtime",
            "start_location": {"lat": 40.99175, "lng": 28.79750},
        },
    ).json()
    assert len(route1["ordered_stops"]) == 2
    assert len(store.route_plans) == 1

    # 6. IAU-T01 boşaltıldı (fill_level=1 -> "empty") -> BackgroundTasks önbelleği siler!
    client.post(
        "/api/v1/measurements",
        json={"container_id": str(c1_id), "fill_level": 1, "status_label": "empty"},
    )
    assert len(store.route_plans) == 0

    # 7. Yeni rota isteğinde artık sadece IAU-T02 (Kritik) rotaya girer!
    route2 = client.post(
        "/api/v1/routes/optimize",
        json={
            "neighborhood_id": str(NEIGHBORHOOD_ID),
            "min_fill_level": 4,
            "mode": "realtime",
            "start_location": {"lat": 40.99175, "lng": 28.79750},
        },
    ).json()
    assert [s["code"] for s in route2["ordered_stops"]] == ["IAU-T02"]
    assert route2["route_id"] != route1["route_id"]
