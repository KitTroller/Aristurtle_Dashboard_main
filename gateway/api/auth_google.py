"""
Google OAuth2 authentication and account binding.

This module is optional — if GOOGLE_CLIENT_ID is not set, all
functions return appropriate "disabled" responses.
"""

import logging

from .config import GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI

logger = logging.getLogger(__name__)


def is_google_oauth_enabled() -> bool:
    """Check if Google OAuth is configured."""
    return bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET)


def get_google_auth_url(state: str = "") -> str:
    """Build the Google OAuth consent screen URL."""
    if not is_google_oauth_enabled():
        raise RuntimeError("Google OAuth is not configured")

    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "state": state,
    }
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return f"https://accounts.google.com/o/oauth2/v2/auth?{query}"


# Full OAuth callback handling will be implemented in Milestone 6.
# For now, this module provides the structure and the enabled/disabled check.
