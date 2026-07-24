from fastapi import APIRouter, Depends, status, Request
from sqlalchemy.orm import Session
from app.dependencies.db import get_db
from app.dependencies.auth import get_current_user, get_current_user_strict
from app.schemas.user import UserCreate, UserLogin, UserUpdate, UserResponse, Token
from app.services.user_service import UserService
from app.models.user import User
from app.config.security import create_access_token

router = APIRouter(prefix="/auth", tags=["Authentication & User Profile"])

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    """
    Register a new user.
    Validates inputs (email and minimum 8-character password) using Pydantic.
    """
    return UserService.register_user(db=db, user_in=user_in)

@router.post("/login", response_model=Token)
def login(
    login_data: UserLogin,
    db: Session = Depends(get_db)
):
    """
    Login endpoint. Requires registered email and password credentials.
    Returns a signed JWT access token on success.
    """
    user = UserService.authenticate_user(db=db, email=login_data.email, password=login_data.password)
    access_token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": access_token, "token_type": "bearer"}

@router.get("/me", response_model=UserResponse)
def get_profile(current_user: User = Depends(get_current_user_strict)):
    """
    Retrieve current logged-in user's profile.
    Requires valid JWT token.
    """
    return current_user

@router.put("/me", response_model=UserResponse)
def update_profile(
    user_in: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update current logged-in user's profile.
    Requires valid JWT token.
    """
    return UserService.update_user_profile(db=db, db_user=current_user, user_in=user_in)
