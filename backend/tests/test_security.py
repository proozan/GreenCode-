from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
from cryptography.hazmat.primitives.asymmetric import ec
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


def test_jwt_auth_verifies_supabase_es256_jwks_without_jwt_secret_and_checks_issuer():
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()

    app = FastAPI()
    app.dependency_overrides[get_settings] = lambda: Settings(
        supabase_url="https://wujrzqnsyuhtxyzqlnma.supabase.co",
        supabase_jwt_secret="",  # ES256 JWKS ile secret olmadan çalışmalı
        auth_required=True,
    )

    @app.get("/protected")
    async def protected_route(user: AuthenticatedUser = Depends(get_current_user)):
        return {"user_id": user.user_id, "role": user.role, "app_role": user.app_role}

    mock_signing_key = MagicMock()
    mock_signing_key.key = public_key
    mock_jwks_client = MagicMock()
    mock_jwks_client.get_signing_key_from_jwt.return_value = mock_signing_key

    now = datetime.now(timezone.utc)
    valid_es256_token = jwt.encode(
        {
            "iss": "https://wujrzqnsyuhtxyzqlnma.supabase.co/auth/v1",
            "sub": "77777777-4444-4444-4444-121212121212",
            "aud": "authenticated",
            "role": "authenticated",
            "app_metadata": {"role": "field_officer"},
            "user_metadata": {"role": "superadmin_spoof_attempt"},
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        private_key,
        algorithm="ES256",
        headers={"kid": "ab79514a-ce49-4692-a97e-76884f6a17fa"},
    )

    wrong_issuer_token = jwt.encode(
        {
            "iss": "https://evil-project.supabase.co/auth/v1",
            "sub": "77777777-4444-4444-4444-121212121212",
            "role": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        private_key,
        algorithm="ES256",
    )

    anon_role_token = jwt.encode(
        {
            "iss": "https://wujrzqnsyuhtxyzqlnma.supabase.co/auth/v1",
            "sub": "77777777-4444-4444-4444-121212121212",
            "role": "anon",
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        private_key,
        algorithm="ES256",
    )

    client = TestClient(app)
    with patch("app.core.security._get_jwks_client", return_value=mock_jwks_client):
        res_ok = client.get("/protected", headers={"Authorization": f"Bearer {valid_es256_token}"})
        assert res_ok.status_code == 200
        # user_metadata ASLA yetkilendirmede kullanılmamalı, yalnızca app_metadata okunmalı
        assert res_ok.json() == {
            "user_id": "77777777-4444-4444-4444-121212121212",
            "role": "authenticated",
            "app_role": "field_officer",
        }

        res_bad_iss = client.get("/protected", headers={"Authorization": f"Bearer {wrong_issuer_token}"})
        assert res_bad_iss.status_code == 401

        res_anon = client.get("/protected", headers={"Authorization": f"Bearer {anon_role_token}"})
        assert res_anon.status_code == 403
