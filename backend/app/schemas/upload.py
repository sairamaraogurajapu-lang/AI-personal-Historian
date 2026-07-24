from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import Optional, List, Dict, Any

class UploadResponse(BaseModel):
    id: int
    user_id: int
    original_filename: str
    stored_filename: str
    file_type: str
    mime_type: str
    file_size: int
    storage_path: str
    upload_timestamp: datetime
    processing_status: str

    # AI processing outputs
    ocr_text: Optional[str] = None
    transcript: Optional[str] = None
    image_metadata: Optional[Dict[str, Any]] = None
    video_metadata: Optional[Dict[str, Any]] = None
    keywords: Optional[List[str]] = None
    named_entities: Optional[Dict[str, Any]] = None
    thumbnail_path: Optional[str] = None
    processing_timestamp: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
