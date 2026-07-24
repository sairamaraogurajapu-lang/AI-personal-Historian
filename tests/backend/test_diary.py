import pytest
from fastapi import status
from datetime import date, timedelta
import io

def get_auth_token(client, email, password, name="Test User"):
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": name
        }
    )
    login_resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": password
        }
    )
    return login_resp.json()["access_token"]

def test_create_diary_entry_success(client):
    """Test creating a diary entry without attachments and checking default fields."""
    token = get_auth_token(client, "diarycreate@example.com", "strongpassword123")
    
    response = client.post(
        "/api/v1/diary",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": "Summer Trip to Paris",
            "date": "2026-07-20",
            "content": "Had a wonderful picnic under the Eiffel Tower. Uncle John joined us.",
            "mood": "Happy",
            "location": "Paris",
            "tags": ["travel", "family"]
        }
    )
    
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["title"] == "Summer Trip to Paris"
    assert data["date"] == "2026-07-20"
    assert data["content"] == "Had a wonderful picnic under the Eiffel Tower. Uncle John joined us."
    assert data["mood"] == "Happy"
    assert data["location"] == "Paris"
    assert "id" in data
    assert data["attachments"] == []
    assert data["processing_status"] == "Pending"

def test_create_diary_with_attachments(client):
    """Test uploading a file first and then linking it to a new diary entry."""
    token = get_auth_token(client, "diaryattach@example.com", "strongpassword123")
    headers = {"Authorization": f"Bearer {token}"}

    # Upload mock image file
    file_content = b"Fake image file binary content for testing attachments"
    upload_resp = client.post(
        "/api/v1/uploads",
        headers=headers,
        files=[("files", ("eiffel.png", io.BytesIO(file_content), "image/png"))]
    )
    assert upload_resp.status_code == status.HTTP_201_CREATED
    upload_id = upload_resp.json()[0]["id"]

    # Create diary entry linking attachment_ids
    response = client.post(
        "/api/v1/diary",
        headers=headers,
        json={
            "title": "Eiffel Tower Photos",
            "date": "2026-07-21",
            "content": "Attached photos taken at the top of Eiffel Tower.",
            "attachment_ids": [upload_id]
        }
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert len(data["attachments"]) == 1
    assert data["attachments"][0]["id"] == upload_id
    assert data["attachments"][0]["original_filename"] == "eiffel.png"

def test_create_diary_validation_errors(client):
    """Test validation errors for empty title, empty content, or invalid privacy value."""
    token = get_auth_token(client, "diaryvalid@example.com", "strongpassword123")
    headers = {"Authorization": f"Bearer {token}"}

    # Empty title
    resp1 = client.post(
        "/api/v1/diary",
        headers=headers,
        json={
            "title": "   ",
            "date": "2026-07-20",
            "content": "Valid content"
        }
    )
    assert resp1.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # Empty content
    resp2 = client.post(
        "/api/v1/diary",
        headers=headers,
        json={
            "title": "Valid Title",
            "date": "2026-07-20",
            "content": "   "
        }
    )
    assert resp2.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # Invalid privacy setting
    resp3 = client.post(
        "/api/v1/diary",
        headers=headers,
        json={
            "title": "Valid Title",
            "date": "2026-07-20",
            "content": "Valid content",
            "privacy": "InvalidPrivacy"
        }
    )
    assert resp3.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

def test_get_diary_entries(client):
    """Test listing all diary entries belonging to the user."""
    token = get_auth_token(client, "diarylist@example.com", "strongpassword123")
    
    client.post(
        "/api/v1/diary",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": "Day 1 in Paris",
            "date": "2026-07-19",
            "content": "Arrived safely in Paris.",
            "mood": "Excited",
            "location": "Paris Airport",
            "tags": ["travel"]
        }
    )
    
    response = client.get(
        "/api/v1/diary",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert len(data) == 1
    assert data[0]["title"] == "Day 1 in Paris"

def test_update_diary_entry(client):
    """Test modifying a diary entry."""
    token = get_auth_token(client, "diaryupdate@example.com", "strongpassword123")
    
    create_resp = client.post(
        "/api/v1/diary",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": "Old Title",
            "date": "2026-07-18",
            "content": "Old Content",
            "mood": "Sad",
            "location": "Old Place",
            "tags": ["old"]
        }
    )
    entry_id = create_resp.json()["id"]
    
    response = client.put(
        f"/api/v1/diary/{entry_id}",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": "New Title",
            "content": "Updated Content",
            "mood": "Joyful"
        }
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["title"] == "New Title"
    assert data["content"] == "Updated Content"
    assert data["mood"] == "Joyful"
    assert data["location"] == "Old Place"

def test_delete_diary_entry(client):
    """Test deleting an entry and trying to fetch it again."""
    token = get_auth_token(client, "diarydelete@example.com", "strongpassword123")
    
    create_resp = client.post(
        "/api/v1/diary",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": "Delete Me",
            "date": "2026-07-17",
            "content": "Short lived diary entry."
        }
    )
    entry_id = create_resp.json()["id"]
    
    response = client.delete(
        f"/api/v1/diary/{entry_id}",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == status.HTTP_204_NO_CONTENT
    
    get_resp = client.get(
        f"/api/v1/diary/{entry_id}",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert get_resp.status_code == status.HTTP_404_NOT_FOUND

def test_semantic_search_and_chat(client, db_session):
    """Test searching diary entries and chatting with the assistant."""
    from app.models.diary import DiaryEntry
    from ai_engine.embeddings.sentence_transformer import get_embedding
    
    token = get_auth_token(client, "diarysearch@example.com", "strongpassword123")
    
    from app.repositories.user_repository import UserRepository
    user = UserRepository.get_by_email(db_session, "diarysearch@example.com")
    
    entry = DiaryEntry(
        user_id=user.id,
        title="John's Birthday Picnic",
        date=date(2026, 6, 15),
        content="Had a lovely outdoor birthday picnic with Uncle Bob in Chicago. We ate pizza and chocolate cake.",
        mood="Wonderful",
        location="Chicago",
        tags=["birthday", "family"],
        keywords=["picnic", "birthday", "pizza", "chicago"],
        named_entities={"people": ["John", "Bob"], "places": ["Chicago"]},
        embedding=get_embedding("Had a lovely outdoor birthday picnic with Uncle Bob in Chicago. We ate pizza and chocolate cake."),
        processing_status="Completed"
    )
    db_session.add(entry)
    db_session.commit()
    
    timeline_resp = client.get(
        "/api/v1/timeline",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert timeline_resp.status_code == status.HTTP_200_OK
    timeline_data = timeline_resp.json()
    assert len(timeline_data) > 0
    assert timeline_data[0]["title"] == "John's Birthday Picnic"

    chat_resp = client.post(
        "/api/v1/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "message": "Do you remember any birthday picnics?"
        }
    )
    assert chat_resp.status_code == status.HTTP_200_OK
    chat_data = chat_resp.json()
    assert "John's Birthday Picnic" in chat_data["response"]
    assert len(chat_data["references"]) > 0

def test_dashboard_stats(client):
    """Test retrieving dashboard statistics including uploads and diary logs."""
    token = get_auth_token(client, "diarydashboard@example.com", "strongpassword123")
    
    today_str = date.today().isoformat()
    yesterday_str = (date.today() - timedelta(days=1)).isoformat()

    client.post(
        "/api/v1/diary",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": "Entry One",
            "date": yesterday_str,
            "content": "Had a nice day in the park.",
            "mood": "Calm",
            "location": "Park",
            "weather": "Sunny",
            "privacy": "Private"
        }
    )
    client.post(
        "/api/v1/diary",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": "Entry Two",
            "date": today_str,
            "content": "Working on writing tests.",
            "mood": "Excited",
            "location": "Home Office",
            "weather": "Rainy",
            "privacy": "Private"
        }
    )
    
    response = client.get(
        "/api/v1/dashboard/stats",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    
    assert "uploads" in data
    assert "diary" in data
    assert data["diary"]["total"] == 2
    assert data["diary"]["streak"] == 2
    assert data["diary"]["entries_this_month"] >= 2
    assert len(data["diary"]["most_common_moods"]) > 0
    assert len(data["diary"]["most_common_locations"]) > 0
    assert len(data["diary"]["monthly_activity"]) > 0
