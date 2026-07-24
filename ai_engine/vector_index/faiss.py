import math
from typing import List, Tuple
from sqlalchemy.orm import Session
from app.models.diary import DiaryEntry
from ai_engine.embeddings.embedding_service import embedding_service

def cosine_similarity(v1: List[float], v2: List[float]) -> float:
    """Calculate the cosine similarity between two vectors."""
    if not v1 or not v2 or len(v1) != len(v2):
        return 0.0
    dot = sum(a * b for a, b in zip(v1, v2))
    norm_a = math.sqrt(sum(a * a for a in v1))
    norm_b = math.sqrt(sum(b * b for b in v2))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)

class VectorIndex:
    @staticmethod
    def search_diary(db: Session, query: str, user_id: int, limit: int = 5) -> List[Tuple[DiaryEntry, float]]:
        """
        Generate embedding for the query and scan user's diary entries, 
        returning entries sorted by cosine similarity score descending.
        """
        query_vector = embedding_service.get_embedding(query)
        entries = db.query(DiaryEntry).filter(
            DiaryEntry.user_id == user_id,
            DiaryEntry.embedding != None
        ).all()
        
        results = []
        for entry in entries:
            score = cosine_similarity(query_vector, entry.embedding)
            results.append((entry, score))
            
        # Sort by score descending
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:limit]
