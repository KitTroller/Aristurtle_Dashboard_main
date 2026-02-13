"""
JWT creation and validation utilities.

Uses HS256 with a shared secret so that all services (gateway, rosbag-api,
future apps) can independently validate tokens.
"""

import jwt
from datetime import datetime, timedelta, timezone

from .config import JWT_SECRET, JWT_ALGORITHM, JWT_SHORT_EXPIRY_HOURS, JWT_LONG_EXPIRY_DAYS


def create_token(email: str, remember_me: bool = False) -> str:
    """Create a signed JWT for the given email."""
    if not JWT_SECRET:
        raise RuntimeError("JWT_SECRET is not configured")

    if remember_me:
        expiry = datetime.now(timezone.utc) + timedelta(days=JWT_LONG_EXPIRY_DAYS)
    else:
        expiry = datetime.now(timezone.utc) + timedelta(hours=JWT_SHORT_EXPIRY_HOURS)

    payload = {
        "sub": email,
        "email": email,
        "iat": datetime.now(timezone.utc),
        "exp": expiry,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def validate_token(token: str) -> dict | None:
    """
    Validate and decode a JWT. Returns the payload dict on success,
    or None if the token is invalid / expired.
    """
    if not JWT_SECRET:
        return None
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None
