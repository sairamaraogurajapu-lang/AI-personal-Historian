import os
import uuid
import logging
from typing import List, Optional
from fastapi import UploadFile
from sqlalchemy.orm import Session
from app.models.upload import Upload
from app.repositories.upload_repository import UploadRepository
from app.utils.exceptions import AppError, InvalidFileTypeError, FileSizeExceededError, UploadNotFoundError

logger = logging.getLogger("app.services.upload_service")

# Use a default path relative to backend root for uploads directory
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "../uploads")

ALLOWED_EXTENSIONS = {
    # Images
    ".jpg": ("image", "images"),
    ".jpeg": ("image", "images"),
    ".png": ("image", "images"),
    ".heic": ("image", "images"),
    # PDFs
    ".pdf": ("pdf", "pdfs"),
    # Videos
    ".mp4": ("video", "videos"),
    ".mov": ("video", "videos"),
    ".avi": ("video", "videos"),
    # Audio
    ".mp3": ("audio", "audio"),
    ".wav": ("audio", "audio"),
    ".m4a": ("audio", "audio"),
    ".webm": ("audio", "audio"),
    # Notes/Docs
    ".txt": ("note", "notes"),
    ".md": ("note", "notes"),
}

# 50 MB limit
MAX_FILE_SIZE = 50 * 1024 * 1024

class UploadService:
    @staticmethod
    def process_file_upload(db: Session, user_id: int, file: UploadFile) -> Upload:
        """
        Process the uploaded file: validate it, save it to disk under the correct folder by type,
        and create metadata entry in the database.
        """
        original_filename = file.filename or "unnamed_file"
        _, ext = os.path.splitext(original_filename)
        ext = ext.lower()
        
        # 1. Validate file extension
        if ext not in ALLOWED_EXTENSIONS:
            logger.warning(f"Rejected file with invalid extension: {original_filename}")
            raise InvalidFileTypeError(
                f"Unsupported file format: '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS.keys())}"
            )
            
        file_type, subfolder = ALLOWED_EXTENSIONS[ext]
        
        # 2. Check file size (Read chunks or seek to verify size)
        size = 0
        try:
            file.file.seek(0, os.SEEK_END)
            size = file.file.tell()
            file.file.seek(0)
        except Exception as e:
            logger.warning(f"Could not determine file size via seek: {e}")
            
        if size > MAX_FILE_SIZE:
            logger.warning(f"Rejected file exceeding size limit: {original_filename} ({size} bytes)")
            raise FileSizeExceededError(
                f"File size {size / (1024 * 1024):.2f}MB exceeds the maximum limit of {MAX_FILE_SIZE / (1024 * 1024)}MB."
            )
            
        # 3. Create folders
        target_dir = os.path.abspath(os.path.join(UPLOAD_DIR, subfolder))
        os.makedirs(target_dir, exist_ok=True)
        
        # 4. Generate unique filename to avoid duplicates/overwriting
        unique_id = uuid.uuid4().hex
        stored_filename = f"{unique_id}{ext}"
        storage_path = os.path.join(target_dir, stored_filename)
        
        # 5. Save the file to disk chunk by chunk
        accumulated_size = 0
        try:
            with open(storage_path, "wb") as f:
                while chunk := file.file.read(1024 * 1024):
                    accumulated_size += len(chunk)
                    if accumulated_size > MAX_FILE_SIZE:
                        raise FileSizeExceededError("File size exceeds 50MB limit.")
                    f.write(chunk)
        except FileSizeExceededError as e:
            if os.path.exists(storage_path):
                os.remove(storage_path)
            raise e
        except Exception as e:
            logger.error(f"Failed to write file to disk: {e}", exc_info=True)
            if os.path.exists(storage_path):
                try:
                    os.remove(storage_path)
                except OSError:
                    pass
            raise AppError("Failed to store the uploaded file.", status_code=500, code="FILE_STORAGE_ERROR")
            
        final_size = size if size > 0 else accumulated_size
        
        # 6. Save metadata to database
        try:
            db_upload = UploadRepository.create(
                db=db,
                user_id=user_id,
                original_filename=original_filename,
                stored_filename=stored_filename,
                file_type=file_type,
                mime_type=file.content_type or "application/octet-stream",
                file_size=final_size,
                storage_path=storage_path,
                processing_status="Pending"
            )
            logger.info(f"File successfully uploaded: {original_filename} saved as {stored_filename} for user {user_id}")
            return db_upload
        except Exception as e:
            logger.error(f"Database metadata registration failed: {e}", exc_info=True)
            if os.path.exists(storage_path):
                try:
                    os.remove(storage_path)
                except OSError:
                    pass
            raise
            
    @staticmethod
    def get_uploads_for_user(db: Session, user_id: int) -> List[Upload]:
        """Retrieve all uploads for a specific user."""
        return UploadRepository.get_by_user_id(db, user_id)
        
    @staticmethod
    def get_upload_by_id(db: Session, upload_id: int, user_id: int) -> Upload:
        """Retrieve a specific upload by ID, validating ownership."""
        db_upload = UploadRepository.get_by_id(db, upload_id)
        if not db_upload or db_upload.user_id != user_id:
            raise UploadNotFoundError()
        return db_upload
        
    @staticmethod
    def delete_upload(db: Session, upload_id: int, user_id: int) -> None:
        """Delete an upload record and its physical file on disk."""
        db_upload = UploadService.get_upload_by_id(db, upload_id, user_id)
        
        # 1. Delete physical file
        if os.path.exists(db_upload.storage_path):
            try:
                os.remove(db_upload.storage_path)
                logger.info(f"Deleted file from storage: {db_upload.storage_path}")
            except OSError as e:
                logger.error(f"Failed to delete file from disk: {db_upload.storage_path}. Error: {e}")
        else:
            logger.warning(f"File to delete not found on disk: {db_upload.storage_path}")
            
        # Delete from Vector DB
        try:
            from vector_db.vector_store import get_vector_store
            store = get_vector_store()
            store.delete_memory(f"upload_{upload_id}")
            logger.info(f"Deleted upload {upload_id} embedding from Vector DB")
        except Exception as e:
            logger.error(f"Failed to delete upload {upload_id} embedding from Vector DB: {e}")
            
        # 2. Delete database entry
        UploadRepository.delete(db, db_upload)
        logger.info(f"Deleted upload record ID {upload_id} for user {user_id}")
