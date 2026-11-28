from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import get_settings
from app.main import create_app


def test_dev_mode_without_database_url_serves_seeded_demo_data_across_all_endpoints():
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_env="development",
        database_url="",
        ors_api_key="",
        auth_required=False,
    )
    client = TestClient(app)

    health = client.get("/health").json()
    assert health["status"] == "ok"
    assert health["storage"] == "in_memory_demo"

    containers_res = client.get("/api/v1/containers?neighborhood_id=11111111-1111-1111-1111-111111111111")
    assert containers_res.status_code == 200
    containers = containers_res.json()["containers"]
    assert len(containers) >= 4

    report_res = client.get("/api/v1/reports/neighborhood/11111111-1111-1111-1111-111111111111?months=6")
    assert report_res.status_code == 200
    assert len(report_res.json()["daily_trends"]) == 7

    route_res = client.post(
        "/api/v1/routes/optimize",
        json={
            "neighborhood_id": "11111111-1111-1111-1111-111111111111",
            "min_fill_level": 4,
            "mode": "realtime",
            "start_location": {"lat": 40.9880, "lng": 29.0240},
        },
    )
    assert route_res.status_code == 200
    assert len(route_res.json()["ordered_stops"]) >= 2


def test_production_mode_without_database_url_returns_503():
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_env="production",
        database_url="",
        auth_required=False,
    )
    client = TestClient(app)

    res = client.get("/api/v1/containers")
    assert res.status_code == 503
