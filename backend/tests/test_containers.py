from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4
import jwt
from datetime import timedelta
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import get_settings
from app.containers.schemas import ContainerItem
from app.containers.service import ContainerConflictError, ContainerNotFoundError, ContainerService, get_container_service
from app.main import create_app


TEST_SECRET = "super-secret-supabase-jwt-key-at-least-32-bytes"
NEIGHBORHOOD_ID = UUID("11111111-1111-1111-1111-111111111111")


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


class InMemoryContainerRepo:
    def __init__(self) -> None:
        self.known_neighborhoods = {NEIGHBORHOOD_ID}
        self.items: list[dict] = [
            {
                "id": UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"),
                "neighborhood_id": NEIGHBORHOOD_ID,
                "code": "KDK-001",
                "lat": 40.9862,
                "lng": 29.0255,
                "capacity_liters": 800,
                "last_fill_level": 4,
                "last_status_label": "risky",
                "last_measured_at": datetime(2026, 11, 28, 0, 15, tzinfo=timezone.utc),
            },
            {
                "id": UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"),
                "neighborhood_id": UUID("22222222-2222-2222-2222-222222222222"),
                "code": "OSM-001",
                "lat": 41.0500,
                "lng": 29.1000,
                "capacity_liters": 1100,
                "last_fill_level": None,
                "last_status_label": None,
                "last_measured_at": None,
            },
        ]

    async def list_containers(
        self,
        neighborhood_id: Optional[UUID] = None,
        bbox: Optional[tuple[float, float, float, float]] = None,
    ) -> list[ContainerItem]:
        results = self.items
        if neighborhood_id is not None:
            results = [r for r in results if r["neighborhood_id"] == neighborhood_id]
        if bbox is not None:
            min_lat, min_lng, max_lat, max_lng = bbox
            results = [
                r
                for r in results
                if min_lat <= r["lat"] <= max_lat and min_lng <= r["lng"] <= max_lng
            ]
        return [ContainerItem(**r) for r in results]

    async def create_container(
        self,
        neighborhood_id: UUID,
        code: str,
        lat: float,
        lng: float,
        capacity_liters: int,
    ) -> ContainerItem:
        if neighborhood_id not in self.known_neighborhoods:
            raise ContainerNotFoundError("Belirtilen mahalle bulunamadı.")
        if any(r["code"] == code for r in self.items):
            raise ContainerConflictError("Bu konteyner kodu zaten kayıtlı.")

        record = {
            "id": uuid4(),
            "neighborhood_id": neighborhood_id,
            "code": code,
            "lat": lat,
            "lng": lng,
            "capacity_liters": capacity_liters,
            "last_fill_level": None,
            "last_status_label": None,
            "last_measured_at": None,
        }
        self.items.append(record)
        return ContainerItem(**record)


def _create_test_client(repo: Optional[InMemoryContainerRepo] = None) -> TestClient:
    app = create_app()
    fake_repo = repo or InMemoryContainerRepo()
    app.dependency_overrides[get_settings] = lambda: Settings(
        supabase_url="https://wujrzqnsyuhtxyzqlnma.supabase.co",
        supabase_jwt_secret=TEST_SECRET,
        auth_required=True,
    )
    app.dependency_overrides[get_container_service] = lambda: ContainerService(fake_repo)
    return TestClient(app)


def test_get_containers_requires_jwt():
    client = _create_test_client()
    res = client.get("/api/v1/containers")
    assert res.status_code == 401


def test_get_containers_by_neighborhood_returns_locked_contract_fields():
    client = _create_test_client()
    res = client.get(
        f"/api/v1/containers?neighborhood_id={NEIGHBORHOOD_ID}",
        headers=_auth_header(),
    )
    assert res.status_code == 200
    data = res.json()
    assert "containers" in data
    assert len(data["containers"]) == 1

    item = data["containers"][0]
    assert set(item.keys()) == {
        "id",
        "neighborhood_id",
        "code",
        "lat",
        "lng",
        "capacity_liters",
        "last_fill_level",
        "last_status_label",
        "last_measured_at",
    }
    assert item["code"] == "KDK-001"
    assert item["last_fill_level"] == 4
    assert item["last_status_label"] == "risky"


def test_get_containers_by_bbox_and_rejects_partial_or_inverted_bbox():
    client = _create_test_client()

    # Valid bbox matching KDK-001 only
    res_ok = client.get(
        "/api/v1/containers?min_lat=40.98&min_lng=29.02&max_lat=40.99&max_lng=29.03",
        headers=_auth_header(),
    )
    assert res_ok.status_code == 200
    assert [c["code"] for c in res_ok.json()["containers"]] == ["KDK-001"]

    # Partial bbox -> 422
    res_partial = client.get(
        "/api/v1/containers?min_lat=40.98&max_lat=40.99",
        headers=_auth_header(),
    )
    assert res_partial.status_code == 422

    # Inverted bbox (min_lat > max_lat) -> 422
    res_inverted = client.get(
        "/api/v1/containers?min_lat=41.00&min_lng=29.02&max_lat=40.98&max_lng=29.03",
        headers=_auth_header(),
    )
    assert res_inverted.status_code == 422


def test_post_container_creates_and_handles_duplicate_or_unknown_neighborhood():
    client = _create_test_client()

    res_created = client.post(
        "/api/v1/containers",
        headers=_auth_header(),
        json={
            "neighborhood_id": str(NEIGHBORHOOD_ID),
            "code": "KDK-002",
            "lat": 40.9845,
            "lng": 29.0281,
            "capacity_liters": 800,
        },
    )
    assert res_created.status_code == 201
    created = res_created.json()
    assert created["code"] == "KDK-002"
    assert created["capacity_liters"] == 800
    assert created["last_fill_level"] is None

    # Duplicate code -> 409
    res_dup = client.post(
        "/api/v1/containers",
        headers=_auth_header(),
        json={
            "neighborhood_id": str(NEIGHBORHOOD_ID),
            "code": "KDK-002",
            "lat": 40.9845,
            "lng": 29.0281,
            "capacity_liters": 800,
        },
    )
    assert res_dup.status_code == 409

    # Unknown neighborhood -> 404
    res_nf = client.post(
        "/api/v1/containers",
        headers=_auth_header(),
        json={
            "neighborhood_id": "99999999-9999-9999-9999-999999999999",
            "code": "KDK-099",
            "lat": 40.9845,
            "lng": 29.0281,
            "capacity_liters": 800,
        },
    )
    assert res_nf.status_code == 404
