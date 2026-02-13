"""
User database for the gateway.

Stores user records created on first IMAP login, plus optional
Google account bindings for OAuth login.
"""

import aiosqlite
import os
from datetime import datetime, timezone
from typing import Optional

from .config import DATABASE_PATH

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    email TEXT PRIMARY KEY,
    google_email TEXT,
    created_at TEXT NOT NULL,
    last_login TEXT NOT NULL
);
"""


async def init_database():
    """Create the users table if it doesn't exist."""
    os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.executescript(_SCHEMA)
        # Enable WAL mode for better concurrent read performance
        await db.execute("PRAGMA journal_mode=WAL")
        await db.commit()


async def upsert_user(email: str) -> dict:
    """
    Create a user record on first login, or update last_login if
    the user already exists. Returns the user dict.
    """
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        # Try to get existing user
        cursor = await db.execute("SELECT * FROM users WHERE email = ?", (email,))
        row = await cursor.fetchone()

        if row:
            await db.execute(
                "UPDATE users SET last_login = ? WHERE email = ?",
                (now, email),
            )
            await db.commit()
            return {**dict(row), "last_login": now}
        else:
            await db.execute(
                "INSERT INTO users (email, google_email, created_at, last_login) VALUES (?, NULL, ?, ?)",
                (email, now, now),
            )
            await db.commit()
            return {"email": email, "google_email": None, "created_at": now, "last_login": now}


async def get_user(email: str) -> Optional[dict]:
    """Get a user by their aristurtle email."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM users WHERE email = ?", (email,))
        row = await cursor.fetchone()
        return dict(row) if row else None


async def get_user_by_google(google_email: str) -> Optional[dict]:
    """Get a user by their linked Google email."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM users WHERE google_email = ?", (google_email,))
        row = await cursor.fetchone()
        return dict(row) if row else None


async def link_google_account(email: str, google_email: str) -> bool:
    """Link a Google account to an existing user."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        result = await db.execute(
            "UPDATE users SET google_email = ? WHERE email = ?",
            (google_email, email),
        )
        await db.commit()
        return result.rowcount > 0


async def unlink_google_account(email: str) -> bool:
    """Remove the Google account link from a user."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        result = await db.execute(
            "UPDATE users SET google_email = NULL WHERE email = ?",
            (email,),
        )
        await db.commit()
        return result.rowcount > 0
