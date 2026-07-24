import logging
from typing import List, Tuple
from sqlalchemy.orm import Session
from app.models.diary import DiaryEntry
from ai_engine.embeddings.embedding_service import embedding_service
from vector_db.vector_store import get_vector_store

logger = logging.getLogger("app.ai_engine.vector_index.chroma")

class ChromaVectorIndex:
    @staticmethod
    def search_diary(db: Session, query: str, user_id: int, limit: int = 5) -> List[Tuple[DiaryEntry, float]]:
        """
        Search user's diary entries semantically using the persistent vector database.
        Maps vector search results back to database DiaryEntry records.
        """
        logger.info(f"ChromaVectorIndex: Searching diary for user {user_id}")
        query_vector = embedding_service.get_embedding(query)
        
        store = get_vector_store()
        results = store.search(
            vector=query_vector,
            user_id=user_id,
            limit=limit,
            filter_type="diary"
        )
        
        diary_results = []
        for res in results:
            try:
                meta = res.get("metadata", {})
                entry_id = meta.get("item_id")
                if entry_id is not None:
                    entry = db.query(DiaryEntry).filter(DiaryEntry.id == int(entry_id)).first()
                    if entry:
                        diary_results.append((entry, res["score"]))
            except Exception as e:
                logger.error(f"ChromaVectorIndex: Failed to map search result back to DiaryEntry: {e}")
                
        return diary_results
