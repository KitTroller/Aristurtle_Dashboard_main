"""
IMAP-based authentication against mail.aristurtle.gr.

Validates credentials by attempting an IMAP SSL login. If the mail
server accepts the credentials, the user is authenticated.
"""

import imaplib
import logging

from .config import IMAP_HOST, IMAP_PORT, IMAP_ALLOWED_DOMAIN

logger = logging.getLogger(__name__)


class IMAPAuthError(Exception):
    """Raised when IMAP authentication fails."""
    pass


async def authenticate_imap(email: str, password: str) -> bool:
    """
    Verify email/password against the IMAP server.

    Only @aristurtle.gr emails are allowed. The actual IMAP connection
    is synchronous (imaplib), but kept short — connect, login, logout.

    Returns True on success, raises IMAPAuthError on failure.
    """
    domain = email.split("@")[-1].lower() if "@" in email else ""
    if domain != IMAP_ALLOWED_DOMAIN:
        raise IMAPAuthError(f"Only @{IMAP_ALLOWED_DOMAIN} accounts are allowed")

    try:
        conn = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
        try:
            conn.login(email, password)
            conn.logout()
            return True
        except imaplib.IMAP4.error as e:
            logger.info("IMAP login failed for %s: %s", email, e)
            raise IMAPAuthError("Invalid email or password")
        finally:
            try:
                conn.shutdown()
            except Exception:
                pass
    except IMAPAuthError:
        raise
    except Exception as e:
        logger.error("IMAP connection error: %s", e)
        raise IMAPAuthError("Mail server unavailable. Please try again later.")
