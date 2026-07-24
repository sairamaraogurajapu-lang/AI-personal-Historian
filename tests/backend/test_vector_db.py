import os
import pytest
from app.config.settings import settings
from ai_engine.embeddings.embedding_service import embedding_service
from vector_db.vector_store import get_vector_store, SimpleVectorStore
from vector_db.search_engine import VectorSearchEngine

@pytest.fixture
def temp_vector_db_dir(tmp_path):
    """Fixture that configures settings to use a temporary vector DB directory."""
    original_db_dir = settings.VECTOR_DB_DIR
    original_db_type = settings.VECTOR_DB_TYPE
    
    settings.VECTOR_DB_DIR = str(tmp_path / "vector_db")
    settings.VECTOR_DB_TYPE = "file" # Use SimpleVectorStore for tests to guarantee zero dependency success
    
    yield str(tmp_path / "vector_db")
    
    settings.VECTOR_DB_DIR = original_db_dir
    settings.VECTOR_DB_TYPE = original_db_type


def test_embedding_service():
    # Test single text embedding
    text = "Today was a wonderful sunny day in the park."
    embedding = embedding_service.get_embedding(text)
    
    assert isinstance(embedding, list)
    assert len(embedding) == 384
    for val in embedding:
        assert isinstance(val, float)
        
    # Test L2 normalization
    norm = sum(x*x for x in embedding) ** 0.5
    assert pytest.approx(norm, abs=1e-5) == 1.0 or pytest.approx(norm, abs=1e-5) == 0.0

    # Test empty text
    empty_emb = embedding_service.get_embedding("")
    assert len(empty_emb) == 384
    assert all(x == 0.0 for x in empty_emb)


def test_simple_vector_store(temp_vector_db_dir):
    store = get_vector_store()
    assert isinstance(store, SimpleVectorStore)
    
    # Generate mock embeddings
    v1 = embedding_service.get_embedding("I love apples")
    v2 = embedding_service.get_embedding("Computers are cool")
    v3 = embedding_service.get_embedding("Hiking in mountains")
    
    # User 1 memories
    store.add_memory(
        memory_id="diary_1",
        vector=v1,
        text="I love apples",
        metadata={"user_id": 1, "type": "diary", "item_id": 1}
    )
    store.add_memory(
        memory_id="upload_1",
        vector=v2,
        text="Computers are cool",
        metadata={"user_id": 1, "type": "upload", "item_id": 1}
    )
    
    # User 2 memory
    store.add_memory(
        memory_id="diary_2",
        vector=v3,
        text="Hiking in mountains",
        metadata={"user_id": 2, "type": "diary", "item_id": 2}
    )
    
    # Search for user 1
    query_v = embedding_service.get_embedding("computers")
    results = store.search(query_v, user_id=1, limit=5)
    
    assert len(results) == 2
    # The first result should be the computer text since it matches semantic "computers"
    assert results[0]["id"] == "upload_1"
    assert results[0]["metadata"]["user_id"] == 1
    
    # Search with type filter
    diary_results = store.search(query_v, user_id=1, limit=5, filter_type="diary")
    assert len(diary_results) == 1
    assert diary_results[0]["id"] == "diary_1"
    
    # Search for user 2
    user2_results = store.search(query_v, user_id=2, limit=5)
    assert len(user2_results) == 1
    assert user2_results[0]["id"] == "diary_2"
    
    # Delete memory
    store.delete_memory("diary_1")
    results_after_delete = store.search(query_v, user_id=1, limit=5)
    assert len(results_after_delete) == 1
    assert results_after_delete[0]["id"] == "upload_1"


def test_vector_search_engine(temp_vector_db_dir):
    store = get_vector_store()
    v1 = embedding_service.get_embedding("Cooking delicious pasta")
    store.add_memory(
        memory_id="diary_5",
        vector=v1,
        text="Cooking delicious pasta",
        metadata={"user_id": 1, "type": "diary", "item_id": 5}
    )
    
    # Use VectorSearchEngine to search
    results = VectorSearchEngine.search_memories("spaghetti recipe", user_id=1, limit=1)
    assert len(results) == 1
    assert results[0]["id"] == "diary_5"
