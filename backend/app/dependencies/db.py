from typing import Generator
from app.config.database import SessionLocal

def get_db() -> Generator:
    """
    Dependency generator for obtaining a database session.
    Yields the session and ensures it is closed after request lifecycle.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
