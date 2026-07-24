from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date, datetime, timedelta
from collections import Counter
from typing import List, Dict, Any
from app.dependencies.db import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.models.upload import Upload
from app.models.diary import DiaryEntry

router = APIRouter(prefix="/dashboard", tags=["Dashboard Analytics"])

def calculate_writing_streak(dates: List[date]) -> int:
    """Calculate the consecutive days writing streak."""
    if not dates:
        return 0
    
    # Sort descending and get unique dates
    unique_dates = sorted(list(set(dates)), reverse=True)
    
    today = date.today()
    yesterday = today - timedelta(days=1)
    
    # Check if the streak is active (latest entry must be today or yesterday)
    latest = unique_dates[0]
    if latest != today and latest != yesterday:
        return 0
        
    streak = 1
    current_date = latest
    
    for next_date in unique_dates[1:]:
        diff = (current_date - next_date).days
        if diff == 1:
            streak += 1
            current_date = next_date
        elif diff > 1:
            break  # Streak broken
            
    return streak

@router.get("/stats")
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve aggregated dashboard statistics for files and diary logs,
    including writing streaks, mood distributions, and timeline charts.
    """
    user_id = current_user.id
    
    # 1. Upload counts by type
    uploads = db.query(Upload).filter(Upload.user_id == user_id).all()
    upload_counts = {
        "images": sum(1 for u in uploads if u.file_type == "image"),
        "audio": sum(1 for u in uploads if u.file_type == "audio"),
        "videos": sum(1 for u in uploads if u.file_type == "video"),
        "docs": sum(1 for u in uploads if u.file_type in ("pdf", "note"))
    }
    
    # 2. Diary statistics
    diary_entries = db.query(DiaryEntry).filter(DiaryEntry.user_id == user_id).all()
    total_diary = len(diary_entries)
    
    # Streak & entries this month
    today = date.today()
    start_of_month = date(today.year, today.month, 1)
    
    diary_dates = [entry.date for entry in diary_entries]
    streak = calculate_writing_streak(diary_dates)
    entries_this_month = sum(1 for d in diary_dates if d >= start_of_month)
    
    # Moods and Locations distributions
    moods = [entry.mood for entry in diary_entries if entry.mood]
    locations = [entry.location for entry in diary_entries if entry.location]
    
    mood_counts = Counter(moods)
    location_counts = Counter(locations)
    
    # Sort and format moods & locations
    most_common_moods = [{"mood": m, "count": c} for m, c in mood_counts.most_common(5)]
    most_common_locations = [{"location": l, "count": c} for l, c in location_counts.most_common(5)]
    
    # 3. Monthly diary activity chart (grouped by month for the last 6 months)
    # Get counts by month
    monthly_activity = {}
    for i in range(5, -1, -1):
        target_date = today - timedelta(days=i * 30)
        month_key = target_date.strftime("%Y-%m")
        display_name = target_date.strftime("%b")
        monthly_activity[month_key] = {"name": display_name, "Entries": 0}
        
    for entry in diary_entries:
        month_key = entry.date.strftime("%Y-%m")
        if month_key in monthly_activity:
            monthly_activity[month_key]["Entries"] += 1
            
    activity_chart = list(monthly_activity.values())
    
    # Combine stats into a unified object
    return {
        "uploads": {
            "total": len(uploads),
            **upload_counts
        },
        "diary": {
            "total": total_diary,
            "streak": streak,
            "entries_this_month": entries_this_month,
            "most_common_moods": most_common_moods,
            "most_common_locations": most_common_locations,
            "monthly_activity": activity_chart
        }
    }
