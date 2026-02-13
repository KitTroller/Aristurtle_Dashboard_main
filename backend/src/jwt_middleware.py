"""
JWT authentication middleware for the Rosbag Manager backend.

Validates the aristurtle_token cookie using the same shared secret
as the gateway service (defense in depth — nginx also checks via
auth_request, but the backend validates independently).

When JWT_SECRET is empty (local development), auth is bypassed.
"""

import jwt
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from .config import JWT_SECRET, JWT_ALGORITHM, JWT_COOKIE_NAME


# Paths that don't require authentication
PUBLIC_PATHS = {"/", "/docs", "/openapi.json", "/redoc"}


class JWTAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Skip auth when JWT_SECRET is not configured (local dev)
        if not JWT_SECRET:
            return await call_next(request)

        # Skip auth for public paths
        if request.url.path in PUBLIC_PATHS:
            return await call_next(request)

        # Skip auth for OPTIONS (CORS preflight)
        if request.method == "OPTIONS":
            return await call_next(request)

        token = request.cookies.get(JWT_COOKIE_NAME)
        if not token:
            raise HTTPException(status_code=401, detail="Not authenticated")

        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            # Attach user email to request state for downstream use
            request.state.user_email = payload.get("email", "")
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid token")

        return await call_next(request)
