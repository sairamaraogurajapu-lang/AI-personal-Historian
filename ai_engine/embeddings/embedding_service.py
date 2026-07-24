import logging
from typing import List
from app.config.settings import settings
from ai_engine.embeddings.embedding_model import (
    BaseEmbeddingModel,
    HashingEmbeddingModel,
    SentenceTransformerEmbeddingModel
)

logger = logging.getLogger("app.ai_engine.embeddings.embedding_service")

class EmbeddingService:
    """
    Main service coordinating embedding generation.
    """
    def __init__(self):
        self._model: BaseEmbeddingModel = self._init_model()

    def _init_model(self) -> BaseEmbeddingModel:
        model_type = getattr(settings, "EMBEDDING_MODEL_TYPE", "hashing").lower()
        model_name = getattr(settings, "EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
        
        logger.info(f"Initializing embedding service with type='{model_type}', model_name='{model_name}'")
        
        if model_type == "sentence-transformers":
            return SentenceTransformerEmbeddingModel(model_name=model_name)
        elif model_type == "hashing":
            return HashingEmbeddingModel()
        else:
            logger.warning(f"Unknown embedding model type '{model_type}'. Defaulting to HashingEmbeddingModel.")
            return HashingEmbeddingModel()

    def get_embedding(self, text: str) -> List[float]:
        """
        Generate semantic vector representation for text.
        """
        if not text:
            # Handle empty input by returning a zero vector (matching hashing model fallback)
            return [0.0] * 384
        return self._model.embed_text(text)

    def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Generate semantic vector representations for multiple texts.
        """
        if not texts:
            return []
        return self._model.embed_texts(texts)

# Global singleton instance for easier importing and usage across the codebase
embedding_service = EmbeddingService()
