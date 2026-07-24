import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, date
from sqlalchemy.orm import Session

from app.models.event import Event
from app.models.diary import DiaryEntry
from app.models.upload import Upload
from ai_engine.event_detection.clustering import EventClusterer, EventDetectorConfig
from app.utils.exceptions import AppError

logger = logging.getLogger("app.services.event_service")

class EventNotFoundError(AppError):
    def __init__(self):
        super().__init__(
            message="Event not found or you do not have permission to access it.",
            status_code=404,
            code="EVENT_NOT_FOUND"
        )

class EventService:
    @staticmethod
    def list_events_for_user(db: Session, user_id: int) -> List[Event]:
        """Retrieve all detected events for a specific user ordered by start date descending."""
        return db.query(Event).filter(Event.user_id == user_id).order_by(Event.start_date.desc()).all()

    @staticmethod
    def get_event_by_id(db: Session, event_id: int, user_id: int) -> Event:
        """Retrieve a specific event by ID, validating ownership."""
        ev = db.query(Event).filter(Event.id == event_id, Event.user_id == user_id).first()
        if not ev:
            raise EventNotFoundError()
        return ev

    @staticmethod
    def detect_and_save_events(
        db: Session,
        user_id: int,
        config: Optional[EventDetectorConfig] = None
    ) -> List[Event]:
        """
        Runs automatic event detection on the user's diary entries and uploads,
        clustering related memories and saving newly detected Event records.
        """
        logger.info(f"EventService: Running automatic event detection for user {user_id}")
        memories_for_clustering: List[Dict[str, Any]] = []

        # 1. Collect Diary Entries
        diary_entries = db.query(DiaryEntry).filter(DiaryEntry.user_id == user_id).all()
        for d in diary_entries:
            memories_for_clustering.append({
                "source_type": "diary",
                "db_id": d.id,
                "title": d.title,
                "date": str(d.date),
                "location": d.location or "",
                "tags": d.tags or [],
                "keywords": d.keywords or [],
                "named_entities": d.named_entities or {},
                "embedding": d.embedding
            })

        # 2. Collect Uploads
        uploads = db.query(Upload).filter(Upload.user_id == user_id).all()
        for u in uploads:
            memories_for_clustering.append({
                "source_type": "upload",
                "db_id": u.id,
                "title": u.original_filename,
                "date": u.upload_timestamp.strftime("%Y-%m-%d"),
                "location": "",
                "tags": [u.file_type] + (u.keywords or []),
                "keywords": u.keywords or [],
                "named_entities": u.named_entities or {},
                "embedding": None
            })

        # 3. Execute clustering
        clusters = EventClusterer.cluster_memories(memories_for_clustering, config)
        saved_events: List[Event] = []

        for cluster in clusters:
            start_d = datetime.strptime(cluster["start_date"], "%Y-%m-%d").date()
            end_d = datetime.strptime(cluster["end_date"], "%Y-%m-%d").date()
            title = cluster["title"]

            # Check if event already exists
            existing_event = db.query(Event).filter(
                Event.user_id == user_id,
                Event.title == title,
                Event.start_date == start_d
            ).first()

            if not existing_event:
                existing_event = Event(
                    user_id=user_id,
                    title=title,
                    description=cluster.get("description"),
                    event_type=cluster.get("event_type", "event"),
                    start_date=start_d,
                    end_date=end_d,
                    location=cluster.get("location"),
                    tags=cluster.get("tags")
                )
                db.add(existing_event)
                db.commit()
                db.refresh(existing_event)

            # Associate memories
            d_ids = [m["db_id"] for m in cluster["memories"] if m["source_type"] == "diary"]
            u_ids = [m["db_id"] for m in cluster["memories"] if m["source_type"] == "upload"]

            if d_ids:
                d_records = db.query(DiaryEntry).filter(DiaryEntry.id.in_(d_ids)).all()
                for d in d_records:
                    if d not in existing_event.diary_entries:
                        existing_event.diary_entries.append(d)

            if u_ids:
                u_records = db.query(Upload).filter(Upload.id.in_(u_ids)).all()
                for u in u_records:
                    if u not in existing_event.uploads:
                        existing_event.uploads.append(u)

            db.commit()
            db.refresh(existing_event)
            saved_events.append(existing_event)

        logger.info(f"EventService: Successfully detected {len(saved_events)} events for user {user_id}")
        return saved_events

    @staticmethod
    def update_event(
        db: Session,
        event_id: int,
        user_id: int,
        title: Optional[str] = None,
        description: Optional[str] = None,
        event_type: Optional[str] = None
    ) -> Event:
        """Update an event's title, description, or type."""
        ev = EventService.get_event_by_id(db, event_id, user_id)
        if title:
            ev.title = title
        if description:
            ev.description = description
        if event_type:
            ev.event_type = event_type

        db.commit()
        db.refresh(ev)
        return ev

    @staticmethod
    def delete_event(db: Session, event_id: int, user_id: int) -> None:
        """Delete an event."""
        ev = EventService.get_event_by_id(db, event_id, user_id)
        db.delete(ev)
        db.commit()
