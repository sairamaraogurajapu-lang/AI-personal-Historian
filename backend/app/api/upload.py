import os
from fastapi import APIRouter, Depends, UploadFile, File, status, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List
from app.dependencies.db import get_db
from app.dependencies.auth import get_current_user
from app.schemas.upload import UploadResponse
from app.services.upload_service import UploadService
from app.models.user import User
from app.config.database import SessionLocal
from ai_engine.pipeline.orchestrator import AIOrchestrator

router = APIRouter(prefix="/uploads", tags=["File Upload & Management"])

def run_pipeline_in_background(upload_id: int):
    """
    Background worker task to trigger the AI Pipeline processing.
    Spawns a new database session to prevent premature session closure.
    """
    db = SessionLocal()
    try:
        AIOrchestrator.trigger_processing(db, upload_id)
    except Exception as e:
        import logging
        logging.getLogger("app").error(f"Background AI Pipeline failed for upload {upload_id}: {e}", exc_info=True)
    finally:
        db.close()

@router.post("", response_model=List[UploadResponse], status_code=status.HTTP_201_CREATED)
def upload_files(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Upload one or more files. Validates size, format, and stores metadata.
    Enqueues the AI Processing Pipeline in the background.
    """
    results = []
    for file in files:
        upload_record = UploadService.process_file_upload(db=db, user_id=current_user.id, file=file)
        results.append(upload_record)
        # Enqueue background pipeline task
        background_tasks.add_task(run_pipeline_in_background, upload_record.id)
    return results

@router.get("", response_model=List[UploadResponse])
def list_uploads(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List all uploaded files metadata for the authenticated user.
    """
    return UploadService.get_uploads_for_user(db=db, user_id=current_user.id)

@router.get("/{id}", response_model=UploadResponse)
def get_upload(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve specific upload metadata by ID.
    """
    return UploadService.get_upload_by_id(db=db, upload_id=id, user_id=current_user.id)

@router.get("/{id}/file")
def get_upload_file(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve the actual file content for the authenticated user (for rendering previews, audio, video, etc.).
    """
    upload_record = UploadService.get_upload_by_id(db=db, upload_id=id, user_id=current_user.id)
    if not os.path.exists(upload_record.storage_path):
        raise HTTPException(status_code=404, detail="File not found on storage server.")
    return FileResponse(
        path=upload_record.storage_path,
        media_type=upload_record.mime_type,
        filename=upload_record.original_filename
    )

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_upload(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete upload metadata and the file from disk.
    """
    UploadService.delete_upload(db=db, upload_id=id, user_id=current_user.id)
    return None
