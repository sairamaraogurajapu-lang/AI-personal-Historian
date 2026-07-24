from typing import Optional, Any
from sqlalchemy.orm import Session
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate, UserUpdate
from app.models.user import User
from app.config.security import get_password_hash, verify_password
from app.utils.exceptions import DuplicateEmailError, InvalidCredentialsError, UnauthorizedError

class UserService:
    @staticmethod
    def register_user(db: Session, user_in: UserCreate) -> User:
        """
        Registers a new user after verifying that the email is not already taken.
        Hashes the password before storing it.
        """
        existing_user = UserRepository.get_by_email(db, user_in.email)
        if existing_user:
            raise DuplicateEmailError("A user with this email address already exists.")
            
        hashed_password = get_password_hash(user_in.password)
        return UserRepository.create(
            db=db,
            email=user_in.email,
            hashed_password=hashed_password,
            full_name=user_in.full_name
        )

    @staticmethod
    def authenticate_user(db: Session, email: str, password: str) -> User:
        """
        Authenticates a user via email and password.
        Raises InvalidCredentialsError on failure.
        """
        user = UserRepository.get_by_email(db, email)
        if not user:
            raise InvalidCredentialsError()
            
        if not verify_password(password, user.hashed_password):
            raise InvalidCredentialsError()
            
        if not user.is_active:
            raise UnauthorizedError("User account is deactivated.")
            
        return user

    @staticmethod
    def get_user_profile(db: Session, user_id: int) -> User:
        """
        Fetches the profile of a user.
        """
        user = UserRepository.get_by_id(db, user_id)
        if not user:
            raise UnauthorizedError("User profile not found.")
        return user

    @staticmethod
    def update_user_profile(db: Session, db_user: User, user_in: UserUpdate) -> User:
        """
        Updates the profile of a user, hashing the password if it's being updated.
        Ensures email uniqueness if email is changed.
        """
        update_data = user_in.model_dump(exclude_unset=True)
        
        if "email" in update_data and update_data["email"] != db_user.email:
            existing_user = UserRepository.get_by_email(db, update_data["email"])
            if existing_user:
                raise DuplicateEmailError("Email address is already in use by another account.")
                
        if "password" in update_data:
            if update_data["password"]:
                update_data["hashed_password"] = get_password_hash(update_data["password"])
            del update_data["password"]
            
        return UserRepository.update(db=db, db_user=db_user, update_data=update_data)
