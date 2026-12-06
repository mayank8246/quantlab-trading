"""Auth + profile + settings. Session = httpOnly cookie holding a signed JWT."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import current_user
from app.models.user import User
from app.schemas.auth import ForgotIn, LoginIn, PasswordChangeIn, ProfileIn, RegisterIn, ResetIn, SettingsIn, SettingsOut, UserOut
from app.services import auth_service
from app.utils.rate_limit import rate_limit
from app.utils.security import create_token

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_cookie(resp: Response, user: User) -> None:
    s = get_settings()
    resp.set_cookie(s.cookie_name, create_token(user.id, user.token_version), max_age=s.access_token_minutes * 60, httponly=True,
                    secure=s.cookie_secure, samesite=s.cookie_samesite, path="/")


def _clear_cookie(resp: Response) -> None:
    s = get_settings()
    resp.delete_cookie(s.cookie_name, path="/", httponly=True, secure=s.cookie_secure, samesite=s.cookie_samesite)


@router.post("/register", response_model=UserOut, status_code=201, dependencies=[Depends(rate_limit("register", 10, 3600))])
def register(body: RegisterIn, response: Response, db: Session = Depends(get_db)):
    user = auth_service.register(db, body.email, body.password, body.display_name)
    _set_cookie(response, user)
    return user


@router.post("/login", response_model=UserOut, dependencies=[Depends(rate_limit("login", 10, 300))])
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = auth_service.authenticate(db, body.email, body.password)
    _set_cookie(response, user)
    return user


@router.post("/logout", status_code=204)
def logout(response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    auth_service.logout_everywhere(db, user)
    _clear_cookie(response)
    response.status_code = 204
    return response


@router.post("/forgot-password", dependencies=[Depends(rate_limit("forgot", 5, 3600))])
def forgot_password(body: ForgotIn, db: Session = Depends(get_db)):
    auth_service.request_reset(db, body.email)
    return {"message": "If an account exists for that email, a reset link has been sent."}


@router.post("/reset-password", dependencies=[Depends(rate_limit("reset", 10, 3600))])
def reset_password(body: ResetIn, response: Response, db: Session = Depends(get_db)):
    auth_service.reset_password(db, body.token, body.new_password)
    _clear_cookie(response)
    return {"message": "Password updated. Please sign in."}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.get("/settings", response_model=SettingsOut)
def get_user_settings(user: User = Depends(current_user)):
    return user.settings


@router.patch("/settings", response_model=SettingsOut)
def update_settings(body: SettingsIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    for k, v in body.model_dump(exclude_unset=True).items():
        if v is not None or k == "default_benchmark_instrument_id":
            setattr(user.settings, k, v)
    db.commit()
    return user.settings


@router.patch("/profile", response_model=UserOut)
def update_profile(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.display_name = body.display_name.strip() or user.display_name
    db.commit()
    return user


@router.post("/password", status_code=204, dependencies=[Depends(rate_limit("password", 10, 3600))])
def change_password(body: PasswordChangeIn, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    auth_service.change_password(db, user, body.current_password, body.new_password)
    _set_cookie(response, user)  # keep this browser signed in with the new token version
    response.status_code = 204
    return response
