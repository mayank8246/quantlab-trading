"""FastAPI dependencies: DB session and the authenticated user (httpOnly cookie session)."""

from __future__ import annotations

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.user import User
from app.utils.errors import AppError
from app.utils.security import decode_token


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(get_settings().cookie_name)
    unauth = AppError(401, "not_authenticated", "Authentication required")
    if not token:
        raise unauth
    payload = decode_token(token)
    if not payload:
        raise unauth
    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active or user.token_version != payload.get("ver"):
        raise unauth  # logged out / password changed / deactivated
    return user
