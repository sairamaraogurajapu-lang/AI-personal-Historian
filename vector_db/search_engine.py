import logging
from typing import List, Optional
from sqlalchemy.orm import Session
from ai_engine.embeddings.embedding_service import embedding_service
from vector_db.vector_store import get_vector_store
from app.models.diary import DiaryEntry
from app.models.upload import Upload

logger = logging.getLogger("app.vector_db.search_engine")

class VectorSearchEngine:
    """
    Search engine interface coordinating semantic query execution
    across all stored memory embeddings with auto-indexing fallback.
    """
    @staticmethod
    def sync_user_embeddings(db: Session, user_id: int):
        """
        Ensure all user's diary entries and uploads are indexed in the active vector store.
        """
        try:
            store = get_vector_store()
            
            # 1. Index Diary Entries
            entries = db.query(DiaryEntry).filter(DiaryEntry.user_id == user_id).all()
            for entry in entries:
                text_to_embed = f"{entry.title}\n{entry.content or ''}\n{entry.location or ''}".strip()
                if text_to_embed:
                    v = embedding_service.get_embedding(text_to_embed)
                    store.add_memory(
                        memory_id=f"diary_{entry.id}",
                        vector=v,
                        text=entry.content or entry.title,
                        metadata={
                            "user_id": user_id,
                            "type": "diary",
                            "item_id": entry.id,
                            "date": str(entry.date),
                            "title": entry.title,
                            "location": entry.location or "",
                            "tags": entry.tags or []
                        }
                    )

            # 2. Index Uploads
            uploads = db.query(Upload).filter(Upload.user_id == user_id).all()
            for upload in uploads:
                desc = upload.ocr_text or upload.transcript or upload.original_filename
                text_to_embed = f"{upload.original_filename}\n{desc}\n{' '.join(upload.keywords or [])}".strip()
                if text_to_embed:
                    v = embedding_service.get_embedding(text_to_embed)
                    store.add_memory(
                        memory_id=f"upload_{upload.id}",
                        vector=v,
                        text=desc,
                        metadata={
                            "user_id": user_id,
                            "type": "upload",
                            "item_id": upload.id,
                            "file_type": upload.file_type,
                            "original_filename": upload.original_filename,
                            "keywords": upload.keywords or []
                        }
                    )
            logger.info(f"VectorSearchEngine: Successfully synced vector DB for user {user_id}")
        except Exception as e:
            logger.error(f"VectorSearchEngine: Failed to sync vector DB for user {user_id}: {e}")

    @staticmethod
    def search_memories(
        query: str,
        user_id: int,
        limit: int = 20,
        filter_type: Optional[str] = None,
        db: Optional[Session] = None
    ) -> List[dict]:
        """
        Query vector database by generating query embedding and performing similarity lookup.
        If db session is passed, ensures memories are synced first if vector store is empty.
        """
        logger.info(f"VectorSearchEngine: Searching for '{query}' for user {user_id} with filter='{filter_type}'")
        try:
            if not query.strip():
                return []

            store = get_vector_store()
            query_vector = embedding_service.get_embedding(query)
            
            results = store.search(
                vector=query_vector,
                user_id=user_id,
                limit=limit,
                filter_type=filter_type
            )
            
            # If no results found and db session is provided, auto-sync and retry once
            if not results and db is not None:
                logger.info("VectorSearchEngine: No vector results found, triggering sync_user_embeddings auto-heal...")
                VectorSearchEngine.sync_user_embeddings(db, user_id)
                results = store.search(
                    vector=query_vector,
                    user_id=user_id,
                    limit=limit,
                    filter_type=filter_type
                )

            # Clamp scores to [0.0, 1.0]
            for r in results:
                r["score"] = max(0.0, min(1.0, float(r.get("score", 0.0))))

            return results
        except Exception as e:
            logger.error(f"VectorSearchEngine: Semantic search failed: {e}")
            return []
