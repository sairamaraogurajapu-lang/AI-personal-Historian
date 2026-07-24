from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
from datetime import date, datetime

class EventBase(BaseModel):
    title: str = Field(..., description="Event title e.g. Goa Vacation or Graduation Day")
    description: Optional[str] = Field(default=None, description="Event summary description")
    event_type: str = Field(default="event", description="Type of event: vacation, graduation, work, birthday, custom")
    start_date: date = Field(..., description="Event start date")
    end_date: date = Field(..., description="Event end date")
    location: Optional[str] = Field(default=None, description="Primary event location")
    tags: List[str] = Field(default_factory=list, description="Tags associated with event")

class EventUpdate(BaseModel):
    title: Optional[str] = Field(default=None)
    description: Optional[str] = Field(default=None)
    event_type: Optional[str] = Field(default=None)

class EventResponse(EventBase):
    id: int
    user_id: int
    memory_count: int = Field(default=0, description="Total number of linked memories")
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class MemoryItemResponse(BaseModel):
    id: str
    item_id: int
    type: str
    title: str
    date: str
    time: Optional[str] = None
    description: Optional[str] = None
    location: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    media_url: Optional[str] = None
    thumbnail_url: Optional[str] = None

class EventDetailResponse(EventResponse):
    memories: List[MemoryItemResponse] = Field(default_factory=list)
