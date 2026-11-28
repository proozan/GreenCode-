from datetime import datetime, timedelta, timezone
import jwt
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import AuthenticatedUser, get_current_user, get_settings


TEST_SECRET = "super-secret-supabase-jwt-key-at-least-32-bytes"


def _build_test_app() -> FastAPI:
    app = FastAPI()
    app.dependency_overrides[get_settings] = lambda: Settings(
        supabase_url="https://wujrzqnsyuhtxyzqlnma.supabase.co",
        supabase_jwt_secret=TEST_SECRET,
        database_url="",
        ors_api_key="",
        auth_required=True,
    )

    @app.get("/protected")
    async def protected_route(user: AuthenticatedUser = Depends(get_current_user)):
        return {"user_id": user.user_id, "role": user.role}

    return app


def test_jwt_auth_accepts_valid_supabase_bearer_token():
    app = _build_test_app()
    client = TestClient(app)

    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": "88888888-4444-4444-4444-121212121212",
            "aud": "authenticated",
            "role": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        TEST_SECRET,
        algorithm="HS256",
    )

    res = client.get("/protected", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json() == {
        "user_id": "88888888-4444-4444-4444-121212121212",
        "role": "authenticated",
    }


def test_jwt_auth_rejects_missing_or_invalid_token():
    app = _build_test_app()
    client = TestClient(app)

    res_missing = client.get("/protected")
    assert res_missing.status_code in (401, 403)

    res_bad = client.get("/protected", headers={"Authorization": "Bearer invalid.token.here"})
    assert res_bad.status_code == 401


def test_jwt_auth_allows_anonymous_when_auth_required_is_false():
    app = FastAPI()
    app.dependency_overrides[get_settings] = lambda: Settings(
        supabase_url="https://wujrzqnsyuhtxyzqlnma.supabase.co",
        supabase_jwt_secret="",
        auth_required=False,
    )

    @app.get("/protected")
    async def protected_route(user: AuthenticatedUser = Depends(get_current_user)):
        return {"user_id": user.user_id, "role": user.role}

    client = TestClient(app)

    res_no_header = client.get("/protected")
    assert res_no_header.status_code == 200
    assert res_no_header.json() == {"user_id": "anonymous", "role": "authenticated"}

    res_any_bearer = client.get("/protected", headers={"Authorization": "Bearer dummy"})
    assert res_any_bearer.status_code == 200
    assert res_any_bearer.json() == {"user_id": "anonymous", "role": "authenticated"}
