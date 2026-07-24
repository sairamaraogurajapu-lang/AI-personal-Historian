from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from datetime import date
from typing import List, Optional, Dict, Any

from app.dependencies.db import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from ai_engine.timeline.timeline_builder import TimelineBuilder

router = APIRouter(prefix="/timeline", tags=["Timeline Feed"])

@router.get("")
def get_timeline_feed(
    start_date: Optional[date] = Query(None, description="Filter from start date (YYYY-MM-DD)"),
    end_date: Optional[date] = Query(None, description="Filter up to end date (YYYY-MM-DD)"),
    media_type: str = Query("all", description="Format filter: 'all', 'diary', 'image', 'pdf', 'audio', 'video', 'note', 'certificate', 'receipt'"),
    event_id: Optional[int] = Query(None, description="Filter memories linked to a specific event ID"),
    limit: int = Query(50, ge=1, le=200, description="Max timeline items to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get a unified chronological timeline feed combining all memories stored in the system:
    Uploaded Images, Videos, Audio Files, PDF Documents, Notes, Daily Diary Entries, Certificates, Receipts.
    Returns memories sorted chronologically (latest first) with linked event information.
    """
    return TimelineBuilder.build_timeline_feed(
        db=db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        media_type=media_type,
        event_id=event_id,
        limit=limit,
        offset=offset
    )
