import json
from typing import List, Union
from pydantic import BeforeValidator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing_extensions import Annotated

def parse_cors(v: Union[str, List[str]]) -> List[str]:
    if isinstance(v, str) and not v.startswith("["):
        return [i.strip() for i in v.split(",")]
    elif isinstance(v, str):
        try:
            return json.loads(v)
        except Exception:
            pass
    return v if isinstance(v, list) else [v]

class Settings(BaseSettings):
    PROJECT_NAME: str = "AI-Powered Personal Historian"
    API_V1_STR: str = "/api/v1"
    
    # PostgreSQL Configuration
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/personal_historian"
    
    # Security Configurations
    SECRET_KEY: str = "supersecretkeychangeinproduction"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 11520  # 8 days
    
    # CORS Origins (comma separated list or JSON list)
    BACKEND_CORS_ORIGINS: Annotated[List[str], BeforeValidator(parse_cors)] = ["*"]
    
    # Embeddings Configuration
    EMBEDDING_MODEL_TYPE: str = "hashing"  # Options: "hashing", "sentence-transformers"
    EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"
    
    # Vector DB Configuration
    VECTOR_DB_TYPE: str = "file"  # Options: "chroma", "faiss", "file"
    VECTOR_DB_DIR: str = "vector_db"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

settings = Settings()
