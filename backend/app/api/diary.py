import logging
from fastapi import APIRouter, Depends, status, BackgroundTasks, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from typing import List

from app.dependencies.db import get_db
from app.dependencies.auth import get_current_user
from app.schemas.diary import DiaryEntryCreate, DiaryEntryUpdate, DiaryEntryResponse
from app.services.diary_service import DiaryService
from app.models.user import User
from app.config.database import SessionLocal
from ai_engine.pipeline.orchestrator import AIOrchestrator
from app.utils.exceptions import AppError

logger = logging.getLogger("app.api.diary")

router = APIRouter(prefix="/diary", tags=["Diary Management"])

def run_diary_pipeline_in_background(entry_id: int):
    """
    Background worker task to trigger the AI Pipeline processing for a diary entry.
    """
    db = SessionLocal()
    try:
        logger.info(f"Background Task: Starting AI Pipeline processing for diary entry ID {entry_id}")
        AIOrchestrator.trigger_diary_processing(db, entry_id)
        logger.info(f"Background Task: Successfully completed AI Pipeline processing for diary entry ID {entry_id}")
    except Exception as e:
        logger.error(f"Background Task Error: AI Pipeline failed for diary entry ID {entry_id}: {e}", exc_info=True)
    finally:
        db.close()

@router.post("", response_model=DiaryEntryResponse, status_code=status.HTTP_201_CREATED)
def create_diary_entry(
    background_tasks: BackgroundTasks,
    entry_data: DiaryEntryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new diary entry and enqueue AI Processing in the background.
    """
    logger.info(f"Incoming Request: POST /api/v1/diary | Authenticated User: {current_user.email} (ID: {current_user.id})")
    logger.info(f"Request Body Payload: title='{entry_data.title}', date='{entry_data.date}', attachments={entry_data.attachment_ids}")

    try:
        entry = DiaryService.create_entry(db=db, user_id=current_user.id, entry_data=entry_data)
        logger.info(f"API Response Success: Diary entry created with ID {entry.id}")

        try:
            background_tasks.add_task(run_diary_pipeline_in_background, entry.id)
            logger.info(f"Background Task Enqueued: AI Pipeline for diary entry ID {entry.id}")
        except Exception as bg_err:
            logger.error(f"Background Task Enqueue Error for entry {entry.id}: {bg_err}")

        return entry
    except AppError as app_err:
        logger.error(f"Application Error creating diary entry for user {current_user.id}: {app_err.message}")
        raise app_err
    except SQLAlchemyError as db_err:
        logger.error(f"Database Error creating diary entry for user {current_user.id}: {db_err}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database transaction error while creating diary entry."
        )
    except Exception as exc:
        logger.error(f"Unexpected Exception creating diary entry for user {current_user.id}: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while saving the diary entry."
        )

@router.get("", response_model=List[DiaryEntryResponse])
def list_diary_entries(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List all diary entries for the authenticated user.
    """
    logger.info(f"Incoming Request: GET /api/v1/diary | Authenticated User: {current_user.email} (ID: {current_user.id})")
    entries = DiaryService.get_entries_for_user(db=db, user_id=current_user.id)
    logger.info(f"API Response Success: Returned {len(entries)} diary entries for user {current_user.id}")
    return entries

@router.get("/{id}", response_model=DiaryEntryResponse)
def get_diary_entry(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve details of a specific diary entry by ID.
    """
    logger.info(f"Incoming Request: GET /api/v1/diary/{id} | Authenticated User: {current_user.email} (ID: {current_user.id})")
    entry = DiaryService.get_entry_by_id(db=db, entry_id=id, user_id=current_user.id)
    logger.info(f"API Response Success: Returned diary entry ID {id}")
    return entry

@router.put("/{id}", response_model=DiaryEntryResponse)
def update_diary_entry(
    id: int,
    background_tasks: BackgroundTasks,
    entry_data: DiaryEntryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Update a diary entry and re-trigger AI processing in the background if content changed.
    """
    logger.info(f"Incoming Request: PUT /api/v1/diary/{id} | Authenticated User: {current_user.email} (ID: {current_user.id})")
    try:
        old_entry = DiaryService.get_entry_by_id(db=db, entry_id=id, user_id=current_user.id)
        content_changed = entry_data.content is not None and entry_data.content != old_entry.content
        
        updated_entry = DiaryService.update_entry(db=db, entry_id=id, user_id=current_user.id, entry_data=entry_data)
        logger.info(f"API Response Success: Updated diary entry ID {id}")

        if content_changed:
            try:
                background_tasks.add_task(run_diary_pipeline_in_background, updated_entry.id)
                logger.info(f"Background Task Enqueued: AI Pipeline update for diary entry ID {updated_entry.id}")
            except Exception as bg_err:
                logger.error(f"Background Task Enqueue Error for entry {updated_entry.id}: {bg_err}")
            
        return updated_entry
    except AppError as app_err:
        logger.error(f"Application Error updating diary entry ID {id}: {app_err.message}")
        raise app_err
    except SQLAlchemyError as db_err:
        logger.error(f"Database Error updating diary entry ID {id}: {db_err}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database transaction error while updating diary entry."
        )

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_diary_entry(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete a diary entry.
    """
    logger.info(f"Incoming Request: DELETE /api/v1/diary/{id} | Authenticated User: {current_user.email} (ID: {current_user.id})")
    DiaryService.delete_entry(db=db, entry_id=id, user_id=current_user.id)
    logger.info(f"API Response Success: Deleted diary entry ID {id}")
    return None
