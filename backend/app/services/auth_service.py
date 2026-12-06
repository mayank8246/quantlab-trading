from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.portfolio import Portfolio
from app.models.user import User, UserSettings
from app.utils.errors import AppError, Conflict, Unprocessable
from urllib.parse import quote

from app.config import get_settings
from app.services import email_service
from app.utils.security import create_reset_token, hash_password, read_reset_token, reset_fingerprint, validate_password_strength, verify_password


def register(db: Session, email: str, password: str, display_name: str) -> User:
    email = email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise Conflict("An account with this email already exists")
    user = User(email=email, password_hash=hash_password(password), display_name=display_name.strip() or email.split("@")[0])
    user.settings = UserSettings()
    db.add(user)
    db.flush()
    db.add(Portfolio(user_id=user.id, name="Paper portfolio", initial_cash=1_000_000.0, cash_balance=1_000_000.0))
    db.commit()
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    ok = verify_password(password, user.password_hash if user else None)
    if not ok or user is None or not user.is_active:
        raise AppError(401, "invalid_credentials", "Invalid email or password")  # same message for every failure
    return user


def logout_everywhere(db: Session, user: User) -> None:
    user.token_version += 1  # invalidates every token issued so far
    db.commit()


def change_password(db: Session, user: User, current: str, new: str) -> None:
    if not verify_password(current, user.password_hash):
        raise AppError(400, "wrong_password", "Current password is incorrect")
    msg = validate_password_strength(new)
    if msg:
        raise Unprocessable(msg)
    user.password_hash = hash_password(new)
    user.token_version += 1
    db.commit()


def request_reset(db: Session, email: str) -> None:
    """Always returns normally: the caller answers identically whether or not the account exists (no account enumeration)."""
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None or not user.is_active:
        return
    link = f"{get_settings().frontend_url.rstrip('/')}/reset-password?token={quote(create_reset_token(user.id, user.password_hash))}"
    email_service.send_reset_link(user.email, link)


def reset_password(db: Session, token: str, new: str) -> None:
    parsed = read_reset_token(token)
    user = db.get(User, parsed[0]) if parsed else None
    if parsed is None or user is None or not user.is_active or reset_fingerprint(user.password_hash) != parsed[1]:
        raise AppError(400, "invalid_reset_token", "This reset link is invalid or has expired. Request a new one.")
    msg = validate_password_strength(new)
    if msg:
        raise Unprocessable(msg)
    user.password_hash = hash_password(new)
    user.token_version += 1  # signs out every existing session
    db.commit()
