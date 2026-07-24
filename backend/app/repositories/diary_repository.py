import logging
from typing import List, Optional
from sqlalchemy.orm import Session
from app.models.diary import DiaryEntry
from app.models.upload import Upload
from app.schemas.diary import DiaryEntryCreate, DiaryEntryUpdate

logger = logging.getLogger("app.repositories.diary_repository")

class DiaryRepository:
    @staticmethod
    def get_by_id(db: Session, entry_id: int, user_id: int) -> Optional[DiaryEntry]:
        """Fetch a diary entry by ID, validating user ownership."""
        return db.query(DiaryEntry).filter(
            DiaryEntry.id == entry_id,
            DiaryEntry.user_id == user_id
        ).first()

    @staticmethod
    def list_entries(db: Session, user_id: int) -> List[DiaryEntry]:
        """List all diary entries belonging to a specific user, sorted by date descending."""
        return db.query(DiaryEntry).filter(
            DiaryEntry.user_id == user_id
        ).order_by(DiaryEntry.date.desc()).all()

    @staticmethod
    def create(db: Session, user_id: int, entry_data: DiaryEntryCreate, attachments: List[Upload]) -> DiaryEntry:
        """Create a new diary entry in the database with linked attachments."""
        logger.info(f"Database Insert: Adding new diary entry '{entry_data.title}' for user_id={user_id} with {len(attachments)} attachments")
        try:
            db_entry = DiaryEntry(
                user_id=user_id,
                title=entry_data.title,
                date=entry_data.date,
                content=entry_data.content,
                mood=entry_data.mood,
                location=entry_data.location,
                weather=entry_data.weather,
                privacy=entry_data.privacy or "Private",
                tags=entry_data.tags or [],
                attachments=attachments,
                processing_status="Pending"
            )
            db.add(db_entry)
            db.commit()
            db.refresh(db_entry)
            logger.info(f"Database Commit: Successfully saved diary entry ID {db_entry.id} for user_id={user_id}")
            return db_entry
        except Exception as e:
            logger.error(f"Database Error on insert diary entry: {e}. Executing session rollback.", exc_info=True)
            db.rollback()
            raise e

    @staticmethod
    def update(db: Session, db_entry: DiaryEntry, entry_data: DiaryEntryUpdate, attachments: Optional[List[Upload]] = None) -> DiaryEntry:
        """Update an existing diary entry."""
        logger.info(f"Database Update: Modifying diary entry ID {db_entry.id} for user_id={db_entry.user_id}")
        try:
            update_data = entry_data.model_dump(exclude_unset=True)
            if "attachment_ids" in update_data:
                del update_data["attachment_ids"]

            for key, value in update_data.items():
                setattr(db_entry, key, value)

            if attachments is not None:
                db_entry.attachments = attachments

            db.commit()
            db.refresh(db_entry)
            logger.info(f"Database Commit: Successfully updated diary entry ID {db_entry.id}")
            return db_entry
        except Exception as e:
            logger.error(f"Database Error on update diary entry {db_entry.id}: {e}. Executing session rollback.", exc_info=True)
            db.rollback()
            raise e

    @staticmethod
    def delete(db: Session, db_entry: DiaryEntry) -> None:
        """Remove a diary entry from the database."""
        logger.info(f"Database Delete: Removing diary entry ID {db_entry.id}")
        try:
            db.delete(db_entry)
            db.commit()
            logger.info(f"Database Commit: Successfully deleted diary entry ID {db_entry.id}")
        except Exception as e:
            logger.error(f"Database Error on delete diary entry {db_entry.id}: {e}. Executing session rollback.", exc_info=True)
            db.rollback()
            raise e
