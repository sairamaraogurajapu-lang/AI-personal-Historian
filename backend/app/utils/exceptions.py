from typing import Any, Optional
from fastapi import status

class AppError(Exception):
    """
    Base exception for all application-specific errors.
    Decoupled from FastAPI HTTP exceptions for clean architecture.
    """
    def __init__(
        self, 
        message: str, 
        status_code: int = status.HTTP_400_BAD_REQUEST, 
        code: str = "BAD_REQUEST", 
        details: Optional[Any] = None
    ):
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details
        super().__init__(message)

class DuplicateEmailError(AppError):
    def __init__(self, message: str = "A user with this email already exists."):
        super().__init__(
            message=message, 
            status_code=status.HTTP_400_BAD_REQUEST, 
            code="DUPLICATE_EMAIL"
        )

class InvalidCredentialsError(AppError):
    def __init__(self, message: str = "Incorrect email or password."):
        super().__init__(
            message=message, 
            status_code=status.HTTP_401_UNAUTHORIZED, 
            code="INVALID_CREDENTIALS"
        )

class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication credentials are required."):
        super().__init__(
            message=message, 
            status_code=status.HTTP_401_UNAUTHORIZED, 
            code="UNAUTHORIZED"
        )

class TokenExpiredError(AppError):
    def __init__(self, message: str = "Authentication token has expired."):
        super().__init__(
            message=message, 
            status_code=status.HTTP_401_UNAUTHORIZED, 
            code="TOKEN_EXPIRED"
        )

class TokenInvalidError(AppError):
    def __init__(self, message: str = "Authentication token is invalid."):
        super().__init__(
            message=message, 
            status_code=status.HTTP_401_UNAUTHORIZED, 
            code="TOKEN_INVALID"
        )

class DatabaseError(AppError):
    def __init__(self, message: str = "A database error occurred."):
        super().__init__(
            message=message, 
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            code="DATABASE_ERROR"
        )

class InvalidFileTypeError(AppError):
    def __init__(self, message: str = "File extension or MIME type not supported."):
        super().__init__(
            message=message, 
            status_code=status.HTTP_400_BAD_REQUEST, 
            code="INVALID_FILE_TYPE"
        )

class FileSizeExceededError(AppError):
    def __init__(self, message: str = "File size exceeds the maximum limit."):
        super().__init__(
            message=message, 
            status_code=status.HTTP_400_BAD_REQUEST, 
            code="FILE_SIZE_EXCEEDED"
        )

class UploadNotFoundError(AppError):
    def __init__(self, message: str = "The requested upload record was not found or access was denied."):
        super().__init__(
            message=message, 
            status_code=status.HTTP_404_NOT_FOUND, 
            code="UPLOAD_NOT_FOUND"
        )

