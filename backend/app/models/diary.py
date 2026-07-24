from sqlalchemy import String, Integer, ForeignKey, DateTime, Text, JSON, Date, Table, Column
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from datetime import datetime, date
from typing import Optional, Dict, List, Any
from app.config.database import Base
from app.models.upload import Upload

# Join table for many-to-many relationship between DiaryEntry and Upload (for attachments)
diary_entry_attachments = Table(
    "diary_entry_attachments",
    Base.metadata,
    Column("diary_entry_id", Integer, ForeignKey("diary_entries.id", ondelete="CASCADE"), primary_key=True),
    Column("upload_id", Integer, ForeignKey("uploads.id", ondelete="CASCADE"), primary_key=True),
)

class DiaryEntry(Base):
    __tablename__ = "diary_entries"
    
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    mood: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    weather: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    privacy: Mapped[str] = mapped_column(String(50), default="Private", nullable=False)
    tags: Mapped[Optional[List[str]]] = mapped_column(JSON, default=list, nullable=True)
    
    # AI processing outputs
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    keywords: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True)
    named_entities: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    embedding: Mapped[Optional[List[float]]] = mapped_column(JSON, nullable=True)
    processing_status: Mapped[str] = mapped_column(String(50), default="Pending", nullable=False) # Pending, Processing, Completed, Failed
    processing_timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    user = relationship("User", backref="diary_entries")
    attachments = relationship("Upload", secondary=diary_entry_attachments, back_populates="diary_entries")

# Explicitly add relation to Upload if back_populates is used
Upload.diary_entries = relationship("DiaryEntry", secondary=diary_entry_attachments, back_populates="attachments")
