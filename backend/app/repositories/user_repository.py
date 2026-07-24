from typing import Optional, Any
from sqlalchemy.orm import Session
from app.models.user import User

class UserRepository:
    @staticmethod
    def get_by_id(db: Session, user_id: int) -> Optional[User]:
        """Fetch a user by their unique database ID."""
        return db.query(User).filter(User.id == user_id).first()

    @staticmethod
    def get_by_email(db: Session, email: str) -> Optional[User]:
        """Fetch a user by their unique email address."""
        return db.query(User).filter(User.email == email).first()

    @staticmethod
    def create(db: Session, email: str, hashed_password: str, full_name: Optional[str] = None) -> User:
        """Create a new user entry in the database."""
        db_user = User(
            email=email,
            hashed_password=hashed_password,
            full_name=full_name
        )
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        return db_user

    @staticmethod
    def update(db: Session, db_user: User, update_data: dict[str, Any]) -> User:
        """Update an existing user entry with new fields."""
        for key, value in update_data.items():
            setattr(db_user, key, value)
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        return db_user

    @staticmethod
    def delete(db: Session, db_user: User) -> None:
        """Remove a user from the database."""
        db.delete(db_user)
        db.commit()
