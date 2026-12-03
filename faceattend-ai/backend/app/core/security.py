from __future__ import annotations

import base64
import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import bcrypt
import jwt
import numpy as np
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: int, email: str, role: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: int, email: str, role: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str, expected_type: Optional[str] = None) -> dict[str, Any]:
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )
    if expected_type and payload.get("type") != expected_type:
        raise jwt.InvalidTokenError(f"Expected {expected_type} token")
    return payload


def _get_fernet() -> Fernet:
    settings = get_settings()
    if settings.BIOMETRIC_ENCRYPTION_KEY:
        key = settings.BIOMETRIC_ENCRYPTION_KEY.encode("utf-8")
    else:
        digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
        key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_embedding(embedding: np.ndarray) -> tuple[bytes, str]:
    """Serialize, hash, and Fernet-encrypt a numerical face embedding vector."""
    arr = np.asarray(embedding, dtype=np.float32).flatten()
    payload = json.dumps(arr.tolist()).encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    encrypted = _get_fernet().encrypt(payload)
    return encrypted, digest


def decrypt_embedding(encrypted_blob: bytes, expected_hash: Optional[str] = None) -> np.ndarray:
    """Decrypt and verify integrity of a stored face embedding vector."""
    try:
        payload = _get_fernet().decrypt(encrypted_blob)
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt biometric embedding; encryption key mismatch or tampered data") from exc

    if expected_hash:
        actual_hash = hashlib.sha256(payload).hexdigest()
        if actual_hash != expected_hash:
            raise ValueError("Biometric embedding integrity check failed")

    vector = json.loads(payload.decode("utf-8"))
    return np.asarray(vector, dtype=np.float32)
