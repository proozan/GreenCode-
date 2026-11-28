from datetime import datetime, timezone
from fastapi.testclient import TestClient

from app.core.constants import (
    DAY_NAMES_TR,
    FILL_LEVEL_TO_LABEL,
    compute_day_of_week,
    validate_level_and_label,
)
from app.main import create_app


def test_health_endpoint_and_cors_wildcard():
    app = create_app()
    client = TestClient(app)

    response = client.get("/health", headers={"Origin": "http://localhost:8081"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "eco-route-backend"
    assert response.headers.get("access-control-allow-origin") == "*"


def test_locked_fill_level_and_day_of_week_contract():
    assert FILL_LEVEL_TO_LABEL == {
        1: "empty",
        2: "low",
        3: "medium",
        4: "risky",
        5: "critical",
    }
    assert DAY_NAMES_TR[0] == "Pazar"
    assert DAY_NAMES_TR[1] == "Pazartesi"
    assert DAY_NAMES_TR[6] == "Cumartesi"

    # 2026-11-29 Pazar -> 0, 2026-11-30 Pazartesi -> 1, 2026-11-28 Cumartesi -> 6
    assert compute_day_of_week(datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)) == 0
    assert compute_day_of_week(datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)) == 1
    assert compute_day_of_week(datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)) == 6

    assert validate_level_and_label(4, "risky") is True
    assert validate_level_and_label(5, "critical") is True
    assert validate_level_and_label(4, "empty") is False
