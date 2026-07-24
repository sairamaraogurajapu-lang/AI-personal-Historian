from typing import Optional, List
from sqlalchemy.orm import Session
from app.models.upload import Upload

class UploadRepository:
    @staticmethod
    def get_by_id(db: Session, upload_id: int) -> Optional[Upload]:
        """Fetch an upload by its unique database ID."""
        return db.query(Upload).filter(Upload.id == upload_id).first()

    @staticmethod
    def get_by_user_id(db: Session, user_id: int) -> List[Upload]:
        """Fetch all uploads belonging to a specific user, sorted by timestamp descending."""
        return db.query(Upload).filter(Upload.user_id == user_id).order_by(Upload.upload_timestamp.desc()).all()

    @staticmethod
    def create(
        db: Session,
        user_id: int,
        original_filename: str,
        stored_filename: str,
        file_type: str,
        mime_type: str,
        file_size: int,
        storage_path: str,
        processing_status: str = "Pending"
    ) -> Upload:
        """Create a new file upload metadata entry in the database."""
        db_upload = Upload(
            user_id=user_id,
            original_filename=original_filename,
            stored_filename=stored_filename,
            file_type=file_type,
            mime_type=mime_type,
            file_size=file_size,
            storage_path=storage_path,
            processing_status=processing_status
        )
        db.add(db_upload)
        db.commit()
        db.refresh(db_upload)
        return db_upload

    @staticmethod
    def delete(db: Session, db_upload: Upload) -> None:
        """Remove a file upload metadata entry from the database."""
        db.delete(db_upload)
        db.commit()
