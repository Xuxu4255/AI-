import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pwdlib.exceptions import HashVerificationError, UnknownHashError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User, UserSession

ACCESS_TOKEN_SECONDS = 30 * 60
JWT_ISSUER = "knowledge-library"
JWT_AUDIENCE = "knowledge-library-api"
JWT_ALGORITHM = "HS256"

password_hasher = PasswordHash.recommended()
dummy_hash = password_hasher.hash(secrets.token_urlsafe(32))
bearer = HTTPBearer(auto_error=False)

# 校验 前端发来的{username, password} ，并且给出哈希
def authenticate_password(password: str, user: User | None) -> bool:
    if user is None:
        password_hasher.verify(password, dummy_hash)
        return False

    stored = user.password_hash
    if re.fullmatch(r"[0-9a-f]{64}", stored):
        legacy_digest = hashlib.sha256(password.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(legacy_digest, stored):
            return False
        user.password_hash = password_hasher.hash(password)
        return True

    try:
        verified, updated_hash = password_hasher.verify_and_update(password, stored)
    except (HashVerificationError, UnknownHashError):
        return False
    if verified and updated_hash:
        user.password_hash = updated_hash
    return verified

# 
def signing_key() -> str:
    if settings.JWT_SECRET is None:
        raise HTTPException(503, "JWT 签名密钥尚未配置")
    return settings.JWT_SECRET.get_secret_value()


# 
def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(db: Session, user: User) -> str:
    now = datetime.now(timezone.utc)
    expiry = now + timedelta(seconds=ACCESS_TOKEN_SECONDS)
    token = jwt.encode(
        {
            "sub": str(user.uid),
            "jti": secrets.token_urlsafe(24),
            "iat": now,
            "exp": expiry,
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
        },
        signing_key(),
        algorithm=JWT_ALGORITHM,
    )
    db.add(UserSession(
        user_id=user.uid,
        token_hash=token_digest(token),
        expires_at=expiry.replace(tzinfo=None),
    ))
    db.commit()
    return token


def unauthorized(detail: str = "请重新登录") -> HTTPException:
    return HTTPException(401, detail, headers={"WWW-Authenticate": "Bearer"})


def get_session(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> UserSession:
    if credentials is None or len(credentials.credentials) > 4096:
        raise unauthorized()

    token = credentials.credentials
    try:
        claims = jwt.decode(
            token,
            signing_key(),
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
            options={"require": ["sub", "iat", "exp", "jti", "iss", "aud"]},
        )
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized() from None

    session = db.scalar(select(UserSession).where(
        UserSession.token_hash == token_digest(token),
        UserSession.user_id == user_id,
        UserSession.expires_at > datetime.now(timezone.utc).replace(tzinfo=None),
    ))
    if session is None:
        raise unauthorized()
    return session


def get_current_user(
    session: UserSession = Depends(get_session),
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, session.user_id)
    if user is None:
        raise unauthorized()
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "需要管理员权限")
    return user
