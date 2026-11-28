from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID
import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import get_settings
from app.main import create_app
from app.reports.schemas import CriticalContainerStat, DailyTrendPoint
from app.reports.service import ReportService, get_report_service


TEST_SECRET = "super-secret-supabase-jwt-key-at-least-32-bytes"
NEIGHBORHOOD_ID = UUID("11111111-1111-1111-1111-111111111111")
CONTAINER_A = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
CONTAINER_B = UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")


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


class InMemoryReportRepo:
    def __init__(self) -> None:
        self.neighborhoods = {NEIGHBORHOOD_ID}
        self.logs = [
            # Pazartesi (1) kayıtları
            {"neighborhood_id": NEIGHBORHOOD_ID, "container_id": CONTAINER_A, "code": "KDK-001", "day_of_week": 1, "fill_level": 5, "months_ago": 1},
            {"neighborhood_id": NEIGHBORHOOD_ID, "container_id": CONTAINER_A, "code": "KDK-001", "day_of_week": 1, "fill_level": 4, "months_ago": 2},
            {"neighborhood_id": NEIGHBORHOOD_ID, "container_id": CONTAINER_B, "code": "KDK-002", "day_of_week": 1, "fill_level": 2, "months_ago": 1},
            # Cuma (5) kayıtları (5 ay önce - 6 aylıkta var, 3 aylıkta yok)
            {"neighborhood_id": NEIGHBORHOOD_ID, "container_id": CONTAINER_B, "code": "KDK-002", "day_of_week": 5, "fill_level": 5, "months_ago": 5},
        ]

    async def neighborhood_exists(self, neighborhood_id: UUID) -> bool:
        return neighborhood_id in self.neighborhoods

    async def fetch_daily_trends(
        self,
        neighborhood_id: UUID,
        months: int,
        day_of_week: Optional[int] = None,
    ) -> list[tuple[int, float, int]]:
        filtered = [
            r for r in self.logs
            if r["neighborhood_id"] == neighborhood_id
            and r["months_ago"] <= months
            and (day_of_week is None or r["day_of_week"] == day_of_week)
        ]
        by_day: dict[int, list[int]] = {}
        for r in filtered:
            by_day.setdefault(r["day_of_week"], []).append(r["fill_level"])

        result = []
        for dow, levels in sorted(by_day.items()):
            avg_val = round(sum(levels) / len(levels), 2)
            rc_count = sum(1 for lv in levels if lv >= 4)
            result.append((dow, avg_val, rc_count))
        return result

    async def fetch_top_critical_containers(
        self,
        neighborhood_id: UUID,
        months: int,
        day_of_week: Optional[int] = None,
        limit: int = 10,
    ) -> list[CriticalContainerStat]:
        filtered = [
            r for r in self.logs
            if r["neighborhood_id"] == neighborhood_id
            and r["months_ago"] <= months
            and (day_of_week is None or r["day_of_week"] == day_of_week)
        ]
        grouped: dict[tuple[UUID, str], list[int]] = {}
        for r in filtered:
            grouped.setdefault((r["container_id"], r["code"]), []).append(r["fill_level"])

        stats: list[CriticalContainerStat] = []
        for (cid, code), levels in grouped.items():
            rc_count = sum(1 for lv in levels if lv >= 4)
            if rc_count > 0:
                stats.append(
                    CriticalContainerStat(
                        container_id=cid,
                        code=code,
                        avg_fill_level=round(sum(levels) / len(levels), 2),
                        risky_critical_count=rc_count,
                    )
                )
        stats.sort(key=lambda s: (-s.avg_fill_level, -s.risky_critical_count, s.code))
        return stats[:limit]


def _create_test_client() -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        supabase_url="https://wujrzqnsyuhtxyzqlnma.supabase.co",
        supabase_jwt_secret=TEST_SECRET,
        auth_required=True,
    )
    app.dependency_overrides[get_report_service] = lambda: ReportService(InMemoryReportRepo())
    return TestClient(app)


def test_reports_endpoint_requires_jwt():
    client = _create_test_client()
    res = client.get(f"/api/v1/reports/neighborhood/{NEIGHBORHOOD_ID}")
    assert res.status_code == 401


def test_reports_6_months_returns_all_7_days_and_sorted_critical_containers():
    client = _create_test_client()
    res = client.get(
        f"/api/v1/reports/neighborhood/{NEIGHBORHOOD_ID}?months=6",
        headers=_auth_header(),
    )
    assert res.status_code == 200
    body = res.json()

    assert set(body.keys()) == {
        "neighborhood_id",
        "period_months",
        "daily_trends",
        "top_critical_containers",
    }
    assert body["neighborhood_id"] == str(NEIGHBORHOOD_ID)
    assert body["period_months"] == 6
    assert len(body["daily_trends"]) == 7

    monday = next(d for d in body["daily_trends"] if d["day_of_week"] == 1)
    assert monday == {
        "day_of_week": 1,
        "day_name": "Pazartesi",
        "avg_fill_level": 3.67,
        "risky_critical_count": 2,
    }
    sunday = next(d for d in body["daily_trends"] if d["day_of_week"] == 0)
    assert sunday == {
        "day_of_week": 0,
        "day_name": "Pazar",
        "avg_fill_level": 0.0,
        "risky_critical_count": 0,
    }

    top = body["top_critical_containers"]
    assert len(top) == 2
    assert top[0]["code"] == "KDK-001"
    assert top[0]["avg_fill_level"] == 4.5
    assert top[0]["risky_critical_count"] == 2
    assert top[1]["code"] == "KDK-002"
    assert top[1]["avg_fill_level"] == 3.5
    assert top[1]["risky_critical_count"] == 1


def test_reports_filters_by_3_months_and_single_day_of_week():
    client = _create_test_client()
    res = client.get(
        f"/api/v1/reports/neighborhood/{NEIGHBORHOOD_ID}?months=3&day_of_week=1",
        headers=_auth_header(),
    )
    assert res.status_code == 200
    body = res.json()
    assert body["period_months"] == 3
    assert len(body["daily_trends"]) == 1
    assert body["daily_trends"][0]["day_of_week"] == 1
    assert body["daily_trends"][0]["day_name"] == "Pazartesi"
    # KDK-002'nin Cuma (5 ay önceki) kritik kaydı dışarıda kaldığı için sadece KDK-001 gelir
    assert [c["code"] for c in body["top_critical_containers"]] == ["KDK-001"]


def test_reports_validates_months_and_day_of_week_and_unknown_neighborhood():
    client = _create_test_client()

    res_bad_months = client.get(
        f"/api/v1/reports/neighborhood/{NEIGHBORHOOD_ID}?months=2",
        headers=_auth_header(),
    )
    assert res_bad_months.status_code == 422

    res_bad_dow = client.get(
        f"/api/v1/reports/neighborhood/{NEIGHBORHOOD_ID}?months=6&day_of_week=7",
        headers=_auth_header(),
    )
    assert res_bad_dow.status_code == 422

    res_not_found = client.get(
        "/api/v1/reports/neighborhood/99999999-9999-9999-9999-999999999999?months=6",
        headers=_auth_header(),
    )
    assert res_not_found.status_code == 404
