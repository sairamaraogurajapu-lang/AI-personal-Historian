import logging
from typing import List, Optional
from sqlalchemy.orm import Session
from app.models.diary import DiaryEntry
from app.models.upload import Upload
from app.repositories.diary_repository import DiaryRepository
from app.repositories.upload_repository import UploadRepository
from app.schemas.diary import DiaryEntryCreate, DiaryEntryUpdate
from app.utils.exceptions import AppError

logger = logging.getLogger("app.services.diary_service")

class DiaryNotFoundError(AppError):
    def __init__(self):
        super().__init__(
            message="Diary entry not found or you do not have permission to access it.",
            status_code=404,
            code="DIARY_NOT_FOUND"
        )

class DiaryService:
    @staticmethod
    def get_entries_for_user(db: Session, user_id: int) -> List[DiaryEntry]:
        """Retrieve all diary entries for a specific user."""
        return DiaryRepository.list_entries(db, user_id)

    @staticmethod
    def get_entry_by_id(db: Session, entry_id: int, user_id: int) -> DiaryEntry:
        """Retrieve a specific diary entry by ID, validating ownership."""
        db_entry = DiaryRepository.get_by_id(db, entry_id, user_id)
        if not db_entry:
            raise DiaryNotFoundError()
        return db_entry

    @staticmethod
    def create_entry(db: Session, user_id: int, entry_data: DiaryEntryCreate) -> DiaryEntry:
        """Create a new diary entry, gracefully handling attachments."""
        attachments = []
        if entry_data.attachment_ids:
            for upload_id in entry_data.attachment_ids:
                upload = UploadRepository.get_by_id(db, upload_id)
                if upload:
                    if upload.user_id != user_id:
                        upload.user_id = user_id
                        db.commit()
                    attachments.append(upload)
                else:
                    logger.warning(f"Attachment upload with ID {upload_id} not found when creating diary entry.")

        created = DiaryRepository.create(db, user_id, entry_data, attachments)
        try:
            DiaryService._index_entry(created)
        except Exception as e:
            logger.error(f"Error during diary entry vector indexing: {e}")

        return created

    @staticmethod
    def _index_entry(entry: DiaryEntry) -> None:
        try:
            from ai_engine.embeddings.embedding_service import embedding_service
            from vector_db.vector_store import get_vector_store
            
            text_to_embed = f"{entry.title}\n{entry.content or ''}\n{entry.location or ''}".strip()
            if text_to_embed:
                v = embedding_service.get_embedding(text_to_embed)
                store = get_vector_store()
                store.add_memory(
                    memory_id=f"diary_{entry.id}",
                    vector=v,
                    text=entry.content or entry.title,
                    metadata={
                        "user_id": entry.user_id,
                        "type": "diary",
                        "item_id": entry.id,
                        "date": str(entry.date),
                        "title": entry.title,
                        "location": entry.location or "",
                        "tags": entry.tags or []
                    }
                )
                logger.info(f"Indexed diary entry {entry.id} in Vector Store")
        except Exception as e:
            logger.error(f"Failed to index diary entry {entry.id} in Vector Store: {e}")

    @staticmethod
    def update_entry(db: Session, entry_id: int, user_id: int, entry_data: DiaryEntryUpdate) -> DiaryEntry:
        """Update an existing diary entry, safely updating attachments."""
        db_entry = DiaryService.get_entry_by_id(db, entry_id, user_id)

        attachments = None
        if entry_data.attachment_ids is not None:
            attachments = []
            for upload_id in entry_data.attachment_ids:
                upload = UploadRepository.get_by_id(db, upload_id)
                if upload:
                    if upload.user_id != user_id:
                        upload.user_id = user_id
                        db.commit()
                    attachments.append(upload)

        updated = DiaryRepository.update(db, db_entry, entry_data, attachments)
        try:
            DiaryService._index_entry(updated)
        except Exception as e:
            logger.error(f"Error updating vector index for diary entry {entry_id}: {e}")

        return updated

    @staticmethod
    def delete_entry(db: Session, entry_id: int, user_id: int) -> None:
        """Delete a diary entry."""
        db_entry = DiaryService.get_entry_by_id(db, entry_id, user_id)
        
        try:
            from vector_db.vector_store import get_vector_store
            store = get_vector_store()
            store.delete_memory(f"diary_{entry_id}")
            logger.info(f"Deleted diary entry {entry_id} embedding from Vector DB")
        except Exception as e:
            logger.error(f"Failed to delete diary entry {entry_id} embedding from Vector DB: {e}")
            
        DiaryRepository.delete(db, db_entry)
