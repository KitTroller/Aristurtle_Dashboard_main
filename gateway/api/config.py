"""
Gateway configuration — all settings from environment variables.
"""

import os

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
GATEWAY_DIR = os.path.dirname(_THIS_DIR)

# IMAP
IMAP_HOST = os.getenv("IMAP_HOST", "mail.aristurtle.gr")
IMAP_PORT = int(os.getenv("IMAP_PORT", "993"))
IMAP_ALLOWED_DOMAIN = os.getenv("IMAP_ALLOWED_DOMAIN", "aristurtle.gr")

# JWT
JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_ALGORITHM = "HS256"
JWT_SHORT_EXPIRY_HOURS = int(os.getenv("JWT_SHORT_EXPIRY_HOURS", "12"))
JWT_LONG_EXPIRY_DAYS = int(os.getenv("JWT_LONG_EXPIRY_DAYS", "30"))
JWT_COOKIE_NAME = "aristurtle_token"

# Google OAuth (optional — disabled if empty)
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "/api/auth/google/callback")

# Database
DATABASE_PATH = os.path.join(GATEWAY_DIR, "data", "users.db")

# Domain (for cookie settings)
DOMAIN = os.getenv("DOMAIN", "localhost")
