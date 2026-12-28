import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt

from app.config import settings
from app.schemas.ai import Scope

ISSUER = "knowledge-library-api"
AUDIENCE = "knowledge-library-mcp"


def signing_key() -> str:
    if settings.MCP_SIGNING_SECRET is not None:
        return settings.MCP_SIGNING_SECRET.get_secret_value()
    if settings.JWT_SECRET is None:
        raise RuntimeError("MCP 签名密钥未配置")
    return hmac.new(
        settings.JWT_SECRET.get_secret_value().encode(),
        b"mcp-internal-v1",
        hashlib.sha256,
    ).hexdigest()


def tool_headers(user_id: int, scope: Scope) -> dict[str, str]:
    now = datetime.now(timezone.utc)
    credential = jwt.encode(
        {
            "sub": str(user_id),
            "scope": scope.model_dump(),
            "iss": ISSUER,
            "aud": AUDIENCE,
            "jti": secrets.token_hex(16),
            "iat": now,
            "exp": now + timedelta(seconds=150),
        },
        signing_key(),
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {credential}"}


def tool_identity(authorization: str) -> tuple[int, Scope]:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token or len(token) > 4096:
        raise ValueError("无有效的工具访问凭据")
    claims = jwt.decode(
        token, signing_key(), algorithms=["HS256"], audience=AUDIENCE, issuer=ISSUER,
        options={"require": ["sub", "iat", "exp", "iss", "aud", "scope", "jti"]},
    )
    return int(claims["sub"]), Scope.model_validate(claims["scope"])
