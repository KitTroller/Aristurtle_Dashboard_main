"""
Pydantic models for the gateway auth API.
"""

from pydantic import BaseModel, EmailStr
from typing import Optional


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    remember_me: bool = False


class LoginResponse(BaseModel):
    message: str
    email: str


class UserResponse(BaseModel):
    email: str
    google_email: Optional[str] = None
    created_at: str
    last_login: str
