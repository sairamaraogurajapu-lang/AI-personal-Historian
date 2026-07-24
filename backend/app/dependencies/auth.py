from typing import Optional
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.config.settings import settings
from app.config.security import decode_access_token, get_password_hash
from app.dependencies.db import get_db
from app.repositories.user_repository import UserRepository
from app.models.user import User
from app.utils.exceptions import TokenInvalidError, UnauthorizedError

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login",
    auto_error=False
)

strict_oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login"
)

def get_default_user(db: Session) -> User:
    """
    Retrieve or create a default healthy active user in the database
    to support seamless passwordless/automatic login.
    """
    default_email = "defaultuser@example.com"
    user = UserRepository.get_by_email(db, email=default_email)
    if not user:
        user = User(
            email=default_email,
            full_name="Default Historian",
            hashed_password=get_password_hash("defaultpass123"),
            is_active=True
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user

def get_current_user(
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(oauth2_scheme)
) -> User:
    """
    Dependency to retrieve the current user.
    If a valid JWT token is provided, returns the authenticated user (by ID or Email).
    If no token or an invalid token is provided, returns the default active user.
    """
    if token:
        payload = decode_access_token(token)
        if payload and payload.get("sub"):
            sub_val = payload.get("sub")
            try:
                user = None
                if str(sub_val).isdigit():
                    user = UserRepository.get_by_id(db, user_id=int(sub_val))
                if not user:
                    user = UserRepository.get_by_email(db, email=str(sub_val))
                if user and user.is_active:
                    return user
            except Exception:
                pass
    return get_default_user(db)

def get_current_user_strict(
    db: Session = Depends(get_db),
    token: str = Depends(strict_oauth2_scheme)
) -> User:
    """
    Strict dependency requiring a valid Bearer token for profile validation endpoints.
    """
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        raise TokenInvalidError("Invalid or expired authentication token.")
    sub_val = payload.get("sub")
    try:
        user = None
        if str(sub_val).isdigit():
            user = UserRepository.get_by_id(db, user_id=int(sub_val))
        if not user:
            user = UserRepository.get_by_email(db, email=str(sub_val))
        if user and user.is_active:
            return user
    except Exception:
        pass
    raise TokenInvalidError("Invalid authentication credentials.")
