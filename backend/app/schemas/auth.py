from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.utils.security import validate_password_strength


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)
    display_name: str = Field(default="", max_length=100)

    @field_validator("password")
    @classmethod
    def _strength(cls, v: str) -> str:
        msg = validate_password_strength(v)
        if msg:
            raise ValueError(msg)
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str = Field(min_length=10, max_length=2000)
    new_password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    display_name: str
    is_admin: bool = False


class SettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    theme: str
    currency: str
    default_benchmark_instrument_id: int | None
    risk_free_rate: float
    data_preferences: dict


class SettingsIn(BaseModel):
    theme: Literal["dark", "light", "system"] | None = None
    currency: Literal["INR", "USD", "EUR", "GBP"] | None = None
    default_benchmark_instrument_id: int | None = None
    risk_free_rate: float | None = Field(default=None, ge=0, le=0.5)
    data_preferences: dict | None = None


class ProfileIn(BaseModel):
    display_name: str = Field(max_length=100)


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=1, max_length=200)

    @field_validator("new_password")
    @classmethod
    def _strength(cls, v: str) -> str:
        msg = validate_password_strength(v)
        if msg:
            raise ValueError(msg)
        return v
