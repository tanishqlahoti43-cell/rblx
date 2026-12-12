from __future__ import annotations

import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(
            token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired authentication token: {exc}",
        )


def _get_fernet() -> Fernet:
    return Fernet(settings.FERNET_MASTER_KEY.encode("utf-8"))


def encrypt_api_key(plaintext: str) -> str:
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_api_key(ciphertext: str) -> str:
    try:
        return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return ""


def mask_api_key(plaintext: str) -> str:
    if len(plaintext) <= 8:
        return "****"
    return f"{plaintext[:4]}...{plaintext[-4:]}"


LOCAL_USER_EMAIL = "creator@robloxstudio.local"


def get_local_user(db: Session) -> User:
    """Return the persistent single-user workspace account used without login."""
    user = db.query(User).filter(User.email == LOCAL_USER_EMAIL).first()
    if not user:
        user = db.query(User).filter(User.is_active == True).first()
    if not user:
        user = User(
            email=LOCAL_USER_EMAIL,
            username="Studio Creator",
            hashed_password=hash_password("local-workspace-only"),
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    from app.models import UserSettings

    if not db.query(UserSettings).filter(UserSettings.user_id == user.id).first():
        db.add(UserSettings(user_id=user.id))
        db.commit()
    return user


def get_current_user(db: Session = Depends(get_db)) -> User:
    return get_local_user(db)


class InMemoryRateLimiter:
    def __init__(self, limit_per_minute: int = 180):
        self.limit = limit_per_minute
        self._buckets: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str) -> None:
        now = time.time()
        window_start = now - 60.0
        entries = [t for t in self._buckets[key] if t >= window_start]
        if len(entries) >= self.limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please slow down requests.",
            )
        entries.append(now)
        self._buckets[key] = entries


rate_limiter = InMemoryRateLimiter(settings.RATE_LIMIT_PER_MINUTE)
