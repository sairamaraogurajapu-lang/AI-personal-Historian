import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, date
from sqlalchemy.orm import Session

from app.models.diary import DiaryEntry
from app.models.upload import Upload
from app.models.event import Event

logger = logging.getLogger("app.ai_engine.timeline.timeline_builder")

class TimelineBuilder:
    """
    Timeline Builder responsible for constructing a unified chronological view
    combining all memory sources (Images, PDFs, Audio, Video, Notes, Daily Diary,
    Certificates, Receipts) and linking detected event context.
    """

    @staticmethod
    def build_timeline_feed(
        db: Session,
        user_id: int,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        media_type: str = "all",
        event_id: Optional[int] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Builds a unified chronological timeline feed combining all memories for a user.
        """
        feed: List[Dict[str, Any]] = []

        # Map event links
        events_by_id = {}
        user_events = db.query(Event).filter(Event.user_id == user_id).all()
        for ev in user_events:
            events_by_id[ev.id] = ev

        # Event-to-memory mappings
        diary_event_map: Dict[int, Event] = {}
        upload_event_map: Dict[int, Event] = {}
        for ev in user_events:
            for d in ev.diary_entries:
                diary_event_map[d.id] = ev
            for u in ev.uploads:
                upload_event_map[u.id] = ev

        # 1. Fetch Diary Entries
        if media_type in ("all", "diary", "journal"):
            d_query = db.query(DiaryEntry).filter(DiaryEntry.user_id == user_id)
            if start_date:
                d_query = d_query.filter(DiaryEntry.date >= start_date)
            if end_date:
                d_query = d_query.filter(DiaryEntry.date <= end_date)

            for entry in d_query.all():
                linked_ev = diary_event_map.get(entry.id)
                if event_id and (not linked_ev or linked_ev.id != event_id):
                    continue

                feed.append({
                    "id": f"diary_{entry.id}",
                    "item_id": entry.id,
                    "type": "diary",
                    "title": entry.title,
                    "date": entry.date.isoformat(),
                    "time": entry.created_at.strftime("%H:%M:%S") if entry.created_at else None,
                    "content": entry.content,
                    "description": entry.content,
                    "mood": entry.mood,
                    "location": entry.location or "",
                    "weather": entry.weather,
                    "tags": entry.tags or [],
                    "keywords": entry.keywords or [],
                    "named_entities": entry.named_entities or {},
                    "processing_status": entry.processing_status,
                    "media_url": None,
                    "thumbnail_url": None,
                    "linked_event": {
                        "id": linked_ev.id,
                        "title": linked_ev.title,
                        "event_type": linked_ev.event_type
                    } if linked_ev else None,
                    "attachments": [
                        {
                            "id": att.id,
                            "filename": att.original_filename,
                            "file_type": att.file_type,
                            "thumbnail": att.thumbnail_path
                        } for att in entry.attachments
                    ]
                })

        # 2. Fetch Uploads (Images, PDFs, Audio, Video, Notes, Certificates, Receipts)
        if media_type != "diary":
            u_query = db.query(Upload).filter(Upload.user_id == user_id)
            if start_date:
                start_dt = datetime.combine(start_date, datetime.min.time())
                u_query = u_query.filter(Upload.upload_timestamp >= start_dt)
            if end_date:
                end_dt = datetime.combine(end_date, datetime.max.time())
                u_query = u_query.filter(Upload.upload_timestamp <= end_dt)

            for upload in u_query.all():
                linked_ev = upload_event_map.get(upload.id)
                if event_id and (not linked_ev or linked_ev.id != event_id):
                    continue

                item_type = upload.file_type.lower()
                if media_type != "all" and media_type != item_type:
                    if not (media_type == "document" and item_type in ("pdf", "note", "certificate", "receipt")):
                        continue

                display_desc = upload.ocr_text or upload.transcript or ""
                if not display_desc and upload.image_metadata:
                    display_desc = upload.image_metadata.get("title") or ""
                if not display_desc:
                    display_desc = f"Uploaded {upload.file_type} memory"

                feed.append({
                    "id": f"upload_{upload.id}",
                    "item_id": upload.id,
                    "type": upload.file_type,
                    "title": upload.original_filename,
                    "date": upload.upload_timestamp.date().isoformat(),
                    "time": upload.upload_timestamp.strftime("%H:%M:%S"),
                    "content": display_desc,
                    "description": display_desc,
                    "file_type": upload.file_type,
                    "mime_type": upload.mime_type,
                    "file_size": upload.file_size,
                    "location": "",
                    "tags": [upload.file_type] + (upload.keywords or []),
                    "keywords": upload.keywords or [],
                    "named_entities": upload.named_entities or {},
                    "processing_status": upload.processing_status,
                    "media_url": f"/uploads/{upload.stored_filename}",
                    "thumbnail_url": f"/uploads/thumbnails/{upload.stored_filename}" if upload.thumbnail_path else None,
                    "linked_event": {
                        "id": linked_ev.id,
                        "title": linked_ev.title,
                        "event_type": linked_ev.event_type
                    } if linked_ev else None
                })

        # Sort timeline feed chronologically by date and time descending (latest first)
        feed.sort(key=lambda x: (x["date"], x.get("time") or "00:00:00"), reverse=True)

        return feed[offset : offset + limit]
