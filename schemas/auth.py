"""Pydantic schemas for User Authentication and Profile endpoints."""
import re
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator


class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100, description="User full name")
    email: EmailStr = Field(..., description="Valid email address")
    password: str = Field(..., min_length=6, max_length=128, description="Account password (min 6 chars)")
    confirm_password: str = Field(..., min_length=6, max_length=128, description="Password confirmation")

    @field_validator("confirm_password")
    @classmethod
    def passwords_match(cls, v: str, info):
        if "password" in info.data and v != info.data["password"]:
            raise ValueError("Passwords do not match.")
        return v

    @field_validator("full_name")
    @classmethod
    def name_must_not_be_blank(cls, v: str):
        v = v.strip()
        if not v:
            raise ValueError("Full name cannot be empty.")
        return v


class UserLoginRequest(BaseModel):
    email: str = Field(..., min_length=1, max_length=255, description="User email or name")
    password: str = Field(..., min_length=1, description="Account password")


class UserProfileResponse(BaseModel):
    id: str
    full_name: str
    email: str
    created_at: Optional[str] = None
    last_login_at: Optional[str] = None
    total_queries: int = 0
    total_recommendations: int = 0


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfileResponse
