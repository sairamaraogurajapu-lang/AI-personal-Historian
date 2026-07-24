import pytest
from datetime import date
from fastapi import status
from app.config.settings import settings

def get_auth_token(client, email, password, name="Test User"):
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": name}
    )
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password}
    )
    return login_resp.json()["access_token"]

@pytest.fixture
def temp_timeline_vector_db_dir(tmp_path):
    original_db_dir = settings.VECTOR_DB_DIR
    original_db_type = settings.VECTOR_DB_TYPE
    
    settings.VECTOR_DB_DIR = str(tmp_path / "vector_db")
    settings.VECTOR_DB_TYPE = "file"
    
    yield str(tmp_path / "vector_db")
    
    settings.VECTOR_DB_DIR = original_db_dir
    settings.VECTOR_DB_TYPE = original_db_type

def test_unified_timeline_feed(client, temp_timeline_vector_db_dir):
    """Test retrieving unified chronological timeline feed across diary entries and uploads."""
    token = get_auth_token(client, "timelineuser@example.com", "strongpassword123")
    headers = {"Authorization": f"Bearer {token}"}

    # Create diary entry
    client.post(
        "/api/v1/diary",
        headers=headers,
        json={
            "title": "Day 1 in Goa",
            "date": "2026-07-20",
            "content": "Landed in Goa and checked into resort.",
            "location": "Goa Beach",
            "tags": ["vacation", "goa", "travel"]
        }
    )

    # Fetch timeline feed
    response = client.get("/api/v1/timeline", headers=headers)
    assert response.status_code == status.HTTP_200_OK
    feed = response.json()

    assert len(feed) >= 1
    assert feed[0]["title"] == "Day 1 in Goa"
    assert feed[0]["type"] == "diary"

def test_automatic_event_detection_and_api(client, temp_timeline_vector_db_dir):
    """Test automatic event clustering logic and event API endpoints."""
    token = get_auth_token(client, "eventuser@example.com", "strongpassword123")
    headers = {"Authorization": f"Bearer {token}"}

    # Create multiple related diary entries on close dates in same location
    client.post(
        "/api/v1/diary",
        headers=headers,
        json={
            "title": "Graduation Convocation Ceremony",
            "date": "2026-07-15",
            "content": "Received degree certificate at university graduation hall.",
            "location": "University Campus",
            "tags": ["graduation", "degree", "celebration"]
        }
    )
    client.post(
        "/api/v1/diary",
        headers=headers,
        json={
            "title": "Graduation Dinner Party",
            "date": "2026-07-16",
            "content": "Celebrated graduation degree with family and friends.",
            "location": "University Campus",
            "tags": ["graduation", "celebration"]
        }
    )

    # Trigger Event Detection
    detect_resp = client.post("/api/v1/events/detect", headers=headers)
    assert detect_resp.status_code == status.HTTP_200_OK
    detected = detect_resp.json()

    assert len(detected) >= 1
    event_id = detected[0]["id"]
    assert detected[0]["memory_count"] >= 2

    # Fetch List of Events
    list_resp = client.get("/api/v1/events", headers=headers)
    assert list_resp.status_code == status.HTTP_200_OK
    events_list = list_resp.json()
    assert len(events_list) >= 1

    # Fetch Event Detail
    detail_resp = client.get(f"/api/v1/events/{event_id}", headers=headers)
    assert detail_resp.status_code == status.HTTP_200_OK
    detail = detail_resp.json()
    assert detail["id"] == event_id
    assert len(detail["memories"]) >= 2

    # Update Event
    update_resp = client.put(
        f"/api/v1/events/{event_id}",
        headers=headers,
        json={"title": "Official Graduation Milestone 2026"}
    )
    assert update_resp.status_code == status.HTTP_200_OK
    assert update_resp.json()["title"] == "Official Graduation Milestone 2026"

    # Delete Event
    del_resp = client.delete(f"/api/v1/events/{event_id}", headers=headers)
    assert del_resp.status_code == status.HTTP_204_NO_CONTENT
