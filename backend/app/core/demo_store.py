from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from app.containers.repository import ContainerConflictError, ContainerNotFoundError
from app.containers.schemas import ContainerItem
from app.core.constants import FILL_LEVEL_TO_LABEL, compute_day_of_week
from app.measurements.schemas import MeasurementResponse
from app.reports.schemas import CriticalContainerStat
from app.routing.schemas import CachedRoutePlan, CandidateContainer, LineStringGeometry

ISTANBUL_TZ = ZoneInfo("Europe/Istanbul")

CAFERAGA_ID = UUID("11111111-1111-1111-1111-111111111111")
OSMANAGA_ID = UUID("22222222-2222-2222-2222-222222222222")


class InMemoryDemoStore:
    """
    Development-only in-memory PostGIS equivalent store used automatically when DATABASE_URL is empty
    and APP_ENV != 'production'. Matches 002_seed_demo.sql so Swagger & mobile work out of the box.
    """

    def __init__(self) -> None:
        self.neighborhoods: set[UUID] = {CAFERAGA_ID, OSMANAGA_ID}
        self.containers: dict[UUID, dict] = {}
        self.fill_logs: list[dict] = []
        self.route_plans: list[CachedRoutePlan] = []
        self._seed_initial_data()

    def _seed_initial_data(self) -> None:
        seed_containers = [
            (UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa001"), CAFERAGA_ID, "IAU-T01", 40.991819, 28.798059, 800),
            (UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa002"), CAFERAGA_ID, "IAU-T02", 40.993323, 28.801202, 800),
            (UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa003"), CAFERAGA_ID, "IAU-T03", 40.994186, 28.793097, 1100),
            (UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa004"), CAFERAGA_ID, "IAU-T04", 40.989401, 28.803651, 800),
        ]
        for cid, nid, code, lat, lng, cap in seed_containers:
            self.containers[cid] = {
                "id": cid,
                "neighborhood_id": nid,
                "code": code,
                "lat": lat,
                "lng": lng,
                "capacity_liters": cap,
            }

        now = datetime.now(ISTANBUL_TZ)
        c_ids = [s[0] for s in seed_containers]
        # Son 24 haftalık örnek geçmiş + güncel son durumlar (KDK-001=4, KDK-002=5, KDK-003=5, KDK-004=2)
        weekly_profiles = {
            c_ids[0]: [3, 4, 4, 3, 4, 5, 4],
            c_ids[1]: [4, 5, 4, 5, 5, 5, 5],
            c_ids[2]: [2, 4, 3, 4, 5, 4, 5],
            c_ids[3]: [1, 2, 2, 3, 2, 3, 2],
        }
        for weeks_back in range(12, 0, -1):
            for day_offset in range(7):
                ts = now - timedelta(days=weeks_back * 7 - day_offset)
                dow = compute_day_of_week(ts)
                for cid in c_ids:
                    lvl = weekly_profiles[cid][dow]
                    self.fill_logs.append(
                        {
                            "id": uuid4(),
                            "container_id": cid,
                            "user_id": None,
                            "fill_level": lvl,
                            "status_label": FILL_LEVEL_TO_LABEL[lvl],
                            "note": None,
                            "measured_at": ts,
                            "day_of_week": dow,
                        }
                    )

        latest_levels = [4, 5, 5, 2]
        for cid, lvl in zip(c_ids, latest_levels):
            self.fill_logs.append(
                {
                    "id": uuid4(),
                    "container_id": cid,
                    "user_id": None,
                    "fill_level": lvl,
                    "status_label": FILL_LEVEL_TO_LABEL[lvl],
                    "note": "Demo başlangıç durumu",
                    "measured_at": now,
                    "day_of_week": compute_day_of_week(now),
                }
            )

    # --- ContainerRepositoryProtocol ---
    async def list_containers(
        self,
        neighborhood_id: Optional[UUID] = None,
        bbox: Optional[tuple[float, float, float, float]] = None,
    ) -> list[ContainerItem]:
        items: list[ContainerItem] = []
        for cid, c in sorted(self.containers.items(), key=lambda kv: kv[1]["code"]):
            if neighborhood_id is not None and c["neighborhood_id"] != neighborhood_id:
                continue
            if bbox is not None:
                min_lat, min_lng, max_lat, max_lng = bbox
                if not (min_lat <= c["lat"] <= max_lat and min_lng <= c["lng"] <= max_lng):
                    continue
            logs = [fl for fl in self.fill_logs if fl["container_id"] == cid]
            last = max(logs, key=lambda x: x["measured_at"]) if logs else None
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
        if neighborhood_id not in self.neighborhoods:
            raise ContainerNotFoundError("Belirtilen mahalle (neighborhood_id) bulunamadı.")
        if any(c["code"] == code for c in self.containers.values()):
            raise ContainerConflictError("Bu konteyner kodu zaten kayıtlı.")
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
        cutoff = datetime.now(ISTANBUL_TZ) - timedelta(days=months * 30)
        by_day: dict[int, list[int]] = {}
        for fl in self.fill_logs:
            c = self.containers.get(fl["container_id"])
            if not c or c["neighborhood_id"] != neighborhood_id:
                continue
            if fl["measured_at"] < cutoff:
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
        cutoff = datetime.now(ISTANBUL_TZ) - timedelta(days=months * 30)
        grouped: dict[UUID, list[int]] = {}
        for fl in self.fill_logs:
            c = self.containers.get(fl["container_id"])
            if not c or c["neighborhood_id"] != neighborhood_id:
                continue
            if fl["measured_at"] < cutoff:
                continue
            if day_of_week is not None and fl["day_of_week"] != day_of_week:
                continue
            grouped.setdefault(fl["container_id"], []).append(fl["fill_level"])

        stats: list[CriticalContainerStat] = []
        for cid, lvls in grouped.items():
            rc = sum(1 for x in lvls if x >= 4)
            if rc > 0:
                stats.append(
                    CriticalContainerStat(
                        container_id=cid,
                        code=self.containers[cid]["code"],
                        avg_fill_level=round(sum(lvls) / len(lvls), 2),
                        risky_critical_count=rc,
                    )
                )
        stats.sort(key=lambda s: (-s.avg_fill_level, -s.risky_critical_count, s.code))
        return stats[:limit]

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
        for cid, c in sorted(self.containers.items(), key=lambda kv: kv[1]["code"]):
            if c["neighborhood_id"] != neighborhood_id:
                continue
            logs = [fl for fl in self.fill_logs if fl["container_id"] == cid]
            if not logs:
                continue
            last = max(logs, key=lambda x: x["measured_at"])
            if last["fill_level"] >= min_fill_level:
                res.append(
                    CandidateContainer(
                        container_id=cid,
                        code=c["code"],
                        lat=c["lat"],
                        lng=c["lng"],
                        fill_level=last["fill_level"],
                    )
                )
        return res

    async def get_historical_candidates(
        self, neighborhood_id: UUID, min_fill_level: int, day_of_week: int
    ) -> list[CandidateContainer]:
        cutoff = datetime.now(ISTANBUL_TZ) - timedelta(days=180)
        grouped: dict[UUID, list[int]] = {}
        for fl in self.fill_logs:
            c = self.containers.get(fl["container_id"])
            if not c or c["neighborhood_id"] != neighborhood_id:
                continue
            if fl["measured_at"] < cutoff or fl["day_of_week"] != day_of_week:
                continue
            grouped.setdefault(fl["container_id"], []).append(fl["fill_level"])

        res: list[CandidateContainer] = []
        for cid, lvls in grouped.items():
            avg = sum(lvls) / len(lvls)
            if avg >= min_fill_level:
                c = self.containers[cid]
                res.append(
                    CandidateContainer(
                        container_id=cid,
                        code=c["code"],
                        lat=c["lat"],
                        lng=c["lng"],
                        fill_level=max(min_fill_level, min(5, int(round(avg)))),
                    )
                )
        return res

    async def get_containers_by_ids(
        self, container_ids: list[UUID]
    ) -> dict[UUID, CandidateContainer]:
        out: dict[UUID, CandidateContainer] = {}
        for cid in container_ids:
            c = self.containers.get(cid)
            if not c:
                continue
            logs = [fl for fl in self.fill_logs if fl["container_id"] == cid]
            last = max(logs, key=lambda x: x["measured_at"]) if logs else None
            out[cid] = CandidateContainer(
                container_id=cid,
                code=c["code"],
                lat=c["lat"],
                lng=c["lng"],
                fill_level=last["fill_level"] if last else 4,
            )
        return out


demo_store = InMemoryDemoStore()
