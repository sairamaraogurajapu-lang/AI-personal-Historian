import abc
import logging
from typing import List
from ai_engine.embeddings.sentence_transformer import get_embedding as get_hashing_embedding

logger = logging.getLogger("app.ai_engine.embeddings.embedding_model")

class BaseEmbeddingModel(abc.ABC):
    """
    Abstract base class for all embedding models.
    """
    @abc.abstractmethod
    def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding vector for a single text string.
        """
        pass

    @abc.abstractmethod
    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embedding vectors for a list of text strings.
        """
        pass


class HashingEmbeddingModel(BaseEmbeddingModel):
    """
    Zero-dependency offline embedding model using word/char hashing.
    Generates a 384-dimensional normalized vector.
    """
    def __init__(self, dimensions: int = 384):
        self.dimensions = dimensions

    def embed_text(self, text: str) -> List[float]:
        return get_hashing_embedding(text, self.dimensions)

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        return [self.embed_text(text) for text in texts]


class SentenceTransformerEmbeddingModel(BaseEmbeddingModel):
    """
    Uses sentence-transformers library to generate high-quality embeddings.
    Falls back to HashingEmbeddingModel if the library is not installed or fails.
    """
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self._model = None
        self._fallback = HashingEmbeddingModel(dimensions=384)
        self._initialized = False

    def _lazy_init(self):
        if self._initialized:
            return
        try:
            from sentence_transformers import SentenceTransformer
            logger.info(f"Loading SentenceTransformer model: {self.model_name}")
            self._model = SentenceTransformer(self.model_name)
            self._initialized = True
        except ImportError:
            logger.warning(
                "sentence-transformers library not installed. "
                "Falling back to zero-dependency HashingEmbeddingModel."
            )
            self._model = None
            self._initialized = True
        except Exception as e:
            logger.error(f"Failed to load SentenceTransformer model {self.model_name}: {e}. Falling back to HashingEmbeddingModel.")
            self._model = None
            self._initialized = True

    def embed_text(self, text: str) -> List[float]:
        self._lazy_init()
        if self._model is not None:
            try:
                # model.encode returns a numpy array, convert to list of floats
                vector = self._model.encode(text, convert_to_numpy=True).tolist()
                return [float(x) for x in vector]
            except Exception as e:
                logger.error(f"SentenceTransformer encoding failed: {e}. Falling back.")
                return self._fallback.embed_text(text)
        return self._fallback.embed_text(text)

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        self._lazy_init()
        if self._model is not None:
            try:
                vectors = self._model.encode(texts, convert_to_numpy=True).tolist()
                return [[float(x) for x in vector] for vector in vectors]
            except Exception as e:
                logger.error(f"SentenceTransformer batch encoding failed: {e}. Falling back.")
                return self._fallback.embed_texts(texts)
        return self._fallback.embed_texts(texts)
