from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional

from app.dependencies.db import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.event import EventResponse, EventDetailResponse, EventUpdate, MemoryItemResponse
from app.services.event_service import EventService

router = APIRouter(prefix="/events", tags=["Automatic Event Detection"])

@router.get("", response_model=List[EventResponse])
def list_events(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List all detected events for the authenticated user ordered by start date descending.
    """
    events = EventService.list_events_for_user(db, current_user.id)
    results = []
    for ev in events:
        mem_count = len(ev.diary_entries) + len(ev.uploads)
        res = EventResponse.model_validate(ev)
        res.memory_count = mem_count
        results.append(res)
    return results

@router.post("/detect", response_model=List[EventResponse])
def detect_events(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Trigger automatic event detection engine to cluster user memories
    (Images, PDFs, Audio, Video, Notes, Daily Diary, Certificates, Receipts)
    into cohesive life events based on date/time proximity, location, named entities, tags, and embeddings.
    """
    saved_events = EventService.detect_and_save_events(db, current_user.id)
    results = []
    for ev in saved_events:
        mem_count = len(ev.diary_entries) + len(ev.uploads)
        res = EventResponse.model_validate(ev)
        res.memory_count = mem_count
        results.append(res)
    return results

@router.get("/{event_id}", response_model=EventDetailResponse)
def get_event_detail(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve details for a specific event along with all its linked memories.
    """
    ev = EventService.get_event_by_id(db, event_id, current_user.id)
    memories: List[MemoryItemResponse] = []

    for d in ev.diary_entries:
        memories.append(MemoryItemResponse(
            id=f"diary_{d.id}",
            item_id=d.id,
            type="diary",
            title=d.title,
            date=str(d.date),
            time=d.created_at.strftime("%H:%M:%S") if d.created_at else None,
            description=d.content,
            location=d.location or "",
            tags=d.tags or [],
            media_url=None,
            thumbnail_url=None
        ))

    for u in ev.uploads:
        desc = u.ocr_text or u.transcript or f"Uploaded {u.file_type} memory"
        memories.append(MemoryItemResponse(
            id=f"upload_{u.id}",
            item_id=u.id,
            type=u.file_type,
            title=u.original_filename,
            date=u.upload_timestamp.strftime("%Y-%m-%d"),
            time=u.upload_timestamp.strftime("%H:%M:%S"),
            description=desc,
            location="",
            tags=u.keywords or [],
            media_url=f"/uploads/{u.stored_filename}",
            thumbnail_url=f"/uploads/thumbnails/{u.stored_filename}" if u.thumbnail_path else None
        ))

    memories.sort(key=lambda m: (m.date, m.time or "00:00:00"), reverse=True)

    res = EventDetailResponse.model_validate(ev)
    res.memory_count = len(memories)
    res.memories = memories
    return res

@router.put("/{event_id}", response_model=EventResponse)
def update_event(
    event_id: int,
    event_update: EventUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Update event title, description, or event type.
    """
    ev = EventService.update_event(
        db=db,
        event_id=event_id,
        user_id=current_user.id,
        title=event_update.title,
        description=event_update.description,
        event_type=event_update.event_type
    )
    res = EventResponse.model_validate(ev)
    res.memory_count = len(ev.diary_entries) + len(ev.uploads)
    return res

@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete a detected event. (Does not delete underlying memories).
    """
    EventService.delete_event(db, event_id, current_user.id)
    return None
