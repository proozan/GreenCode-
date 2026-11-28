from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID, uuid4
import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import get_settings
from app.main import create_app
from app.measurements.schemas import MeasurementResponse
from app.measurements.service import MeasurementService, get_measurement_service


TEST_SECRET = "super-secret-supabase-jwt-key-at-least-32-bytes"
CONTAINER_ID = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
NEIGHBORHOOD_ID = UUID("11111111-1111-1111-1111-111111111111")
USER_ID = UUID("88888888-4444-4444-4444-121212121212")


def _auth_header() -> dict[str, str]:
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(USER_ID),
            "role": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        TEST_SECRET,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


class InMemoryMeasurementRepo:
    def __init__(self) -> None:
        self.container_neighborhoods: dict[UUID, UUID] = {
            CONTAINER_ID: NEIGHBORHOOD_ID,
        }
        self.saved_logs: list[dict] = []
        self.invalidated_neighborhoods: list[UUID] = []

    async def get_container_neighborhood_id(self, container_id: UUID) -> Optional[UUID]:
        return self.container_neighborhoods.get(container_id)

    async def insert_fill_log(
        self,
        container_id: UUID,
        user_id: UUID,
        fill_level: int,
        status_label: str,
        note: Optional[str],
        measured_at: datetime,
        day_of_week: int,
    ) -> MeasurementResponse:
        row = {
            "id": uuid4(),
            "container_id": container_id,
            "user_id": user_id,
            "fill_level": fill_level,
            "status_label": status_label,
            "note": note,
            "day_of_week": day_of_week,
            "measured_at": measured_at,
        }
        self.saved_logs.append(row)
        return MeasurementResponse(
            id=row["id"],
            container_id=container_id,
            fill_level=fill_level,
            status_label=status_label,
            day_of_week=day_of_week,
            measured_at=measured_at,
        )

    async def clear_route_cache_for_neighborhood(self, neighborhood_id: UUID) -> None:
        self.invalidated_neighborhoods.append(neighborhood_id)


def _create_test_client(repo: InMemoryMeasurementRepo) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        supabase_url="https://wujrzqnsyuhtxyzqlnma.supabase.co",
        supabase_jwt_secret=TEST_SECRET,
        auth_required=True,
    )
    app.dependency_overrides[get_measurement_service] = lambda: MeasurementService(repo)
    return TestClient(app)


def test_post_measurement_saves_log_computes_day_and_clears_route_cache_in_background():
    repo = InMemoryMeasurementRepo()
    client = _create_test_client(repo)

    res = client.post(
        "/api/v1/measurements",
        headers=_auth_header(),
        json={
            "container_id": str(CONTAINER_ID),
            "fill_level": 5,
            "status_label": "critical",
            "note": "Konteyner tamamen taşmış durumda",
        },
    )

    assert res.status_code == 201
    body = res.json()
    assert set(body.keys()) == {
        "id",
        "container_id",
        "fill_level",
        "status_label",
        "day_of_week",
        "measured_at",
    }
    assert body["container_id"] == str(CONTAINER_ID)
    assert body["fill_level"] == 5
    assert body["status_label"] == "critical"
    assert 0 <= body["day_of_week"] <= 6

    # BackgroundTasks should have invalidated the container's neighborhood route_plans cache
    assert repo.invalidated_neighborhoods == [NEIGHBORHOOD_ID]
    assert repo.saved_logs[0]["user_id"] == USER_ID


def test_post_measurement_rejects_mismatched_level_and_label_or_invalid_range():
    repo = InMemoryMeasurementRepo()
    client = _create_test_client(repo)

    # fill_level=4 ("risky") sent with "empty" -> 422
    res_mismatch = client.post(
        "/api/v1/measurements",
        headers=_auth_header(),
        json={
            "container_id": str(CONTAINER_ID),
            "fill_level": 4,
            "status_label": "empty",
        },
    )
    assert res_mismatch.status_code == 422

    # fill_level=6 (outside 1..5) -> 422
    res_range = client.post(
        "/api/v1/measurements",
        headers=_auth_header(),
        json={
            "container_id": str(CONTAINER_ID),
            "fill_level": 6,
            "status_label": "critical",
        },
    )
    assert res_range.status_code == 422


def test_post_measurement_returns_404_when_container_not_found():
    repo = InMemoryMeasurementRepo()
    client = _create_test_client(repo)

    res = client.post(
        "/api/v1/measurements",
        headers=_auth_header(),
        json={
            "container_id": "99999999-9999-9999-9999-999999999999",
            "fill_level": 3,
            "status_label": "medium",
        },
    )
    assert res.status_code == 404
    assert repo.invalidated_neighborhoods == []
