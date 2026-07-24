import pytest
from fastapi import status

def test_register_user_success(client):
    """Test successful user registration."""
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "testuser@example.com",
            "password": "strongpassword123",
            "full_name": "Test User"
        }
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["email"] == "testuser@example.com"
    assert data["full_name"] == "Test User"
    assert "id" in data
    assert "hashed_password" not in data

def test_register_user_duplicate_email(client):
    """Test registration failure on duplicate email."""
    # First registration
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "duplicate@example.com",
            "password": "strongpassword123",
            "full_name": "Duplicate User"
        }
    )
    # Second registration with same email
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "duplicate@example.com",
            "password": "strongpassword123",
            "full_name": "Duplicate User 2"
        }
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "DUPLICATE_EMAIL"

def test_register_user_invalid_email(client):
    """Test input validation for malformed email addresses."""
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "invalid-email",
            "password": "strongpassword123",
            "full_name": "Invalid User"
        }
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "VALIDATION_ERROR"

def test_register_user_short_password(client):
    """Test password length validation constraint (min 8 chars)."""
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "shortpwd@example.com",
            "password": "short",
            "full_name": "Short Pwd"
        }
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "VALIDATION_ERROR"

def test_login_success(client):
    """Test successful login and JWT generation using JSON credentials."""
    # Register user
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "loginuser@example.com",
            "password": "strongpassword123",
            "full_name": "Login User"
        }
    )
    # Login
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "loginuser@example.com",
            "password": "strongpassword123"
        }
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

def test_login_invalid_credentials(client):
    """Test login failure on incorrect password."""
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "nonexistent@example.com",
            "password": "wrongpassword"
        }
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "INVALID_CREDENTIALS"

def test_get_profile_success(client):
    """Test retrieving user profile information using the authorization token."""
    # Register and Login
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "profileuser@example.com",
            "password": "strongpassword123",
            "full_name": "Profile User"
        }
    )
    login_resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": "profileuser@example.com",
            "password": "strongpassword123"
        }
    )
    token = login_resp.json()["access_token"]
    
    # Get Profile
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["email"] == "profileuser@example.com"
    assert data["full_name"] == "Profile User"

def test_get_profile_unauthorized(client):
    """Test retrieving user profile without authorization header."""
    response = client.get("/api/v1/auth/me")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "HTTP_401"

def test_update_profile_success(client):
    """Test updating user profile name and email address."""
    # Register and Login
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "updateuser@example.com",
            "password": "strongpassword123",
            "full_name": "Before Update"
        }
    )
    login_resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": "updateuser@example.com",
            "password": "strongpassword123"
        }
    )
    token = login_resp.json()["access_token"]
    
    # Update Profile
    response = client.put(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "full_name": "After Update",
            "email": "newemail@example.com"
        }
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["full_name"] == "After Update"
    assert data["email"] == "newemail@example.com"

def test_update_profile_duplicate_email(client):
    """Test profile email update failing when the email is already in use by another user."""
    # Register user 1
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "userone@example.com",
            "password": "strongpassword123",
            "full_name": "User One"
        }
    )
    # Register and login user 2
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "usertwo@example.com",
            "password": "strongpassword123",
            "full_name": "User Two"
        }
    )
    login_resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": "usertwo@example.com",
            "password": "strongpassword123"
        }
    )
    token = login_resp.json()["access_token"]
    
    # Attempt to update User Two's email to User One's email
    response = client.put(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "email": "userone@example.com"
        }
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "DUPLICATE_EMAIL"
