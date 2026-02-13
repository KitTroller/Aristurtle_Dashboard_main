"""
Gateway Auth API — FastAPI application.

Endpoints:
    POST /login     — IMAP authentication, sets JWT cookie
    POST /logout    — Clears JWT cookie
    GET  /me        — Returns current user info from JWT
    GET  /verify    — 200 if valid JWT, 401 if not (for nginx auth_request)
    GET  /google/enabled — Whether Google OAuth is configured
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .config import JWT_COOKIE_NAME, JWT_LONG_EXPIRY_DAYS, JWT_SHORT_EXPIRY_HOURS, DOMAIN
from .models import LoginRequest, LoginResponse, UserResponse
from .auth_imap import authenticate_imap, IMAPAuthError
from .auth_google import is_google_oauth_enabled
from .jwt_utils import create_token, validate_token
from .database import init_database, upsert_user, get_user

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("gateway")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_database()
    logger.info("Gateway database initialized")
    yield


app = FastAPI(
    title="ARISTURTLE Gateway Auth API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tightened by nginx in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _set_jwt_cookie(response: Response, token: str, remember_me: bool):
    """Set the JWT as an HTTP-only cookie."""
    if remember_me:
        max_age = JWT_LONG_EXPIRY_DAYS * 86400
    else:
        # Session cookie — no max_age means browser deletes on close
        max_age = None

    response.set_cookie(
        key=JWT_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
        max_age=max_age,
    )


def _get_token_from_request(request: Request) -> str | None:
    """Extract JWT from cookie."""
    return request.cookies.get(JWT_COOKIE_NAME)


@app.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, response: Response):
    """Authenticate via IMAP and set JWT cookie."""
    try:
        await authenticate_imap(body.email, body.password)
    except IMAPAuthError as e:
        raise HTTPException(status_code=401, detail=str(e))

    # Create or update user record
    await upsert_user(body.email)

    # Issue JWT
    token = create_token(body.email, remember_me=body.remember_me)
    _set_jwt_cookie(response, token, body.remember_me)

    logger.info("User logged in: %s (remember_me=%s)", body.email, body.remember_me)
    return LoginResponse(message="Login successful", email=body.email)


@app.post("/logout")
async def logout(response: Response):
    """Clear the JWT cookie."""
    response.delete_cookie(
        key=JWT_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=True,
        samesite="lax",
    )
    return {"message": "Logged out"}


@app.get("/me", response_model=UserResponse)
async def get_current_user(request: Request):
    """Return current user info from the JWT cookie."""
    token = _get_token_from_request(request)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    payload = validate_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user = await get_user(payload["email"])
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return UserResponse(**user)


@app.get("/verify")
async def verify_token(request: Request):
    """
    Lightweight verification for nginx auth_request.
    Returns 200 if the JWT cookie is valid, 401 otherwise.
    """
    token = _get_token_from_request(request)
    if not token:
        raise HTTPException(status_code=401, detail="No token")

    payload = validate_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")

    return {"status": "ok", "email": payload["email"]}


@app.get("/google/enabled")
async def google_oauth_status():
    """Check if Google OAuth is configured (for frontend UI toggle)."""
    return {"enabled": is_google_oauth_enabled()}
