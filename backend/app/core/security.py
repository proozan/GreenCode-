from dataclasses import dataclass
from functools import lru_cache
from typing import Optional

import jwt
from jwt import PyJWKClient
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_cached_settings

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    role: str = "authenticated"
    email: Optional[str] = None
    app_role: Optional[str] = None


def get_settings() -> Settings:
    return get_cached_settings()


@lru_cache(maxsize=4)
def _get_jwks_client(supabase_url: str) -> PyJWKClient:
    jwks_url = f"{supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
    return PyJWKClient(jwks_url, lifespan=3600)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        if not settings.auth_required:
            return AuthenticatedUser(user_id="anonymous", role="authenticated")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Eksik veya geçersiz Authorization Bearer başlığı.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    expected_issuer = (
        f"{settings.supabase_url.rstrip('/')}/auth/v1" if settings.supabase_url.strip() else None
    )

    try:
        unverified_header = jwt.get_unverified_header(token)
        alg = unverified_header.get("alg", "HS256")

        if alg in ("ES256", "RS256") and settings.supabase_url:
            signing_key = _get_jwks_client(settings.supabase_url).get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=[alg],
                options={"verify_aud": False},
            )
        else:
            if not settings.supabase_jwt_secret:
                if not settings.auth_required:
                    return AuthenticatedUser(user_id="anonymous", role="authenticated")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="HS256 token doğrulaması için SUPABASE_JWT_SECRET yapılandırılmamış.",
                )
            payload = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
    except HTTPException:
        raise
    except jwt.PyJWTError as exc:
        if not settings.auth_required:
            return AuthenticatedUser(user_id="anonymous", role="authenticated")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Geçersiz veya süresi dolmuş erişim token'ı.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    token_issuer = payload.get("iss")
    if expected_issuer and token_issuer and str(token_issuer).rstrip("/") != expected_issuer:
        if not settings.auth_required:
            return AuthenticatedUser(user_id="anonymous", role="authenticated")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token sağlayıcısı (iss) bu Supabase projesiyle eşleşmiyor.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if not user_id:
        if not settings.auth_required:
            return AuthenticatedUser(user_id="anonymous", role="authenticated")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token içinde kullanıcı kimliği (sub) bulunamadı.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    role = str(payload.get("role", ""))
    if settings.auth_required and role != "authenticated":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Korumalı uç noktalara yalnızca giriş yapmış (authenticated) kullanıcılar erişebilir.",
        )

    # Supabase güvenlik kuralı: ASLA user_metadata okuma; yalnızca sunucu kontrollü app_metadata kullan!
    app_meta = payload.get("app_metadata")
    app_role = str(app_meta["role"]) if isinstance(app_meta, dict) and "role" in app_meta else None

    return AuthenticatedUser(
        user_id=str(user_id),
        role=role or "authenticated",
        email=payload.get("email"),
        app_role=app_role,
    )
