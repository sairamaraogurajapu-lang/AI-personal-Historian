from pydantic import BaseModel, ConfigDict, field_validator
from datetime import datetime, date
from typing import Optional, List, Dict, Any
from app.schemas.upload import UploadResponse

class DiaryEntryBase(BaseModel):
    title: str
    date: date
    content: str
    mood: Optional[str] = None
    location: Optional[str] = None
    tags: Optional[List[str]] = []
    weather: Optional[str] = None
    privacy: Optional[str] = "Private"

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Diary entry title cannot be empty or whitespace-only.")
        return v.strip()

    @field_validator("content")
    @classmethod
    def validate_content(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Diary entry content cannot be empty or whitespace-only.")
        return v.strip()

    @field_validator("privacy")
    @classmethod
    def validate_privacy(cls, v: Optional[str]) -> str:
        if not v:
            return "Private"
        clean_v = v.strip().capitalize()
        if clean_v not in ("Private", "Shared"):
            raise ValueError("Privacy setting must be either 'Private' or 'Shared'.")
        return clean_v

    @field_validator("tags", mode="before")
    @classmethod
    def sanitize_tags(cls, v):
        if not v:
            return []
        if isinstance(v, str):
            return [t.strip() for t in v.split(",") if t.strip()]
        if isinstance(v, list):
            return [str(t).strip() for t in v if str(t).strip()]
        return []

    @field_validator("date", mode="before")
    @classmethod
    def parse_date(cls, v):
        if not v:
            return date.today()
        if isinstance(v, date) and not isinstance(v, datetime):
            return v
        if isinstance(v, datetime):
            return v.date()
        if isinstance(v, str):
            try:
                return datetime.strptime(v[:10], "%Y-%m-%d").date()
            except Exception:
                return date.today()
        return date.today()

class DiaryEntryCreate(DiaryEntryBase):
    attachment_ids: Optional[List[int]] = []

class DiaryEntryUpdate(BaseModel):
    title: Optional[str] = None
    date: Optional[date] = None
    content: Optional[str] = None
    mood: Optional[str] = None
    location: Optional[str] = None
    tags: Optional[List[str]] = None
    weather: Optional[str] = None
    privacy: Optional[str] = None
    attachment_ids: Optional[List[int]] = None

    @field_validator("title")
    @classmethod
    def validate_optional_title(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not v.strip():
            raise ValueError("Diary entry title cannot be empty or whitespace-only.")
        return v.strip() if v else None

    @field_validator("content")
    @classmethod
    def validate_optional_content(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not v.strip():
            raise ValueError("Diary entry content cannot be empty or whitespace-only.")
        return v.strip() if v else None

    @field_validator("privacy")
    @classmethod
    def validate_optional_privacy(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean_v = v.strip().capitalize()
        if clean_v not in ("Private", "Shared"):
            raise ValueError("Privacy setting must be either 'Private' or 'Shared'.")
        return clean_v

    @field_validator("date", mode="before")
    @classmethod
    def parse_optional_date(cls, v):
        if v is None:
            return None
        if isinstance(v, date) and not isinstance(v, datetime):
            return v
        if isinstance(v, datetime):
            return v.date()
        if isinstance(v, str):
            try:
                return datetime.strptime(v[:10], "%Y-%m-%d").date()
            except Exception:
                return date.today()
        return None

class DiaryEntryResponse(DiaryEntryBase):
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime
    processing_status: str
    processing_timestamp: Optional[datetime] = None
    summary: Optional[str] = None
    keywords: Optional[List[str]] = None
    named_entities: Optional[Dict[str, Any]] = None
    attachments: List[UploadResponse] = []

    model_config = ConfigDict(from_attributes=True)
