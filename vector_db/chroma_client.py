import os
import logging
from typing import List, Optional

logger = logging.getLogger("app.vector_db.chroma_client")

class ChromaVectorStore:
    def __init__(self, persist_dir: str):
        self.persist_dir = persist_dir
        self.client = None
        self.collection = None
        self._initialized = False

    def _init_db(self):
        if self._initialized:
            return
        try:
            import chromadb
            os.makedirs(self.persist_dir, exist_ok=True)
            self.client = chromadb.PersistentClient(path=self.persist_dir)
            self.collection = self.client.get_or_create_collection(
                name="personal_historian",
                metadata={"hnsw:space": "cosine"}
            )
            self._initialized = True
            logger.info(f"ChromaDB initialized successfully at {self.persist_dir}")
        except ImportError:
            logger.error("ChromaDB library is not installed.")
            raise RuntimeError("ChromaDB library not installed. Please install 'chromadb'.")
        except Exception as e:
            logger.error(f"Failed to initialize ChromaDB: {e}")
            raise

    def add_memory(self, memory_id: str, vector: List[float], text: str, metadata: dict):
        self._init_db()
        clean_metadata = {}
        for k, v in metadata.items():
            if isinstance(v, (list, dict)):
                import json
                clean_metadata[k] = json.dumps(v)
            else:
                clean_metadata[k] = v
                
        self.collection.upsert(
            ids=[memory_id],
            embeddings=[vector],
            documents=[text],
            metadatas=[clean_metadata]
        )

    def add_memories(self, ids: List[str], vectors: List[List[float]], texts: List[str], metadatas: List[dict]):
        self._init_db()
        clean_metadatas = []
        for metadata in metadatas:
            clean_m = {}
            for k, v in metadata.items():
                if isinstance(v, (list, dict)):
                    import json
                    clean_m[k] = json.dumps(v)
                else:
                    clean_m[k] = v
            clean_metadatas.append(clean_m)

        self.collection.upsert(
            ids=ids,
            embeddings=vectors,
            documents=texts,
            metadatas=clean_metadatas
        )

    def search(self, vector: List[float], user_id: int, limit: int = 5, filter_type: Optional[str] = None) -> List[dict]:
        self._init_db()
        where_filter = {"user_id": user_id}
        if filter_type:
            where_filter["type"] = filter_type

        results = self.collection.query(
            query_embeddings=[vector],
            n_results=limit,
            where=where_filter
        )
        
        formatted = []
        if results and results["ids"] and results["ids"][0]:
            ids = results["ids"][0]
            documents = results["documents"][0] if results["documents"] else [None] * len(ids)
            metadatas = results["metadatas"][0] if results["metadatas"] else [None] * len(ids)
            distances = results["distances"][0] if results["distances"] else [0.0] * len(ids)
            
            for i in range(len(ids)):
                # Chroma cosine distance is 1 - CosineSimilarity. So Similarity = 1 - distance.
                score = 1.0 - distances[i] if distances[i] is not None else 0.0
                
                meta = dict(metadatas[i]) if metadatas[i] else {}
                for k, v in meta.items():
                    if isinstance(v, str) and (v.startswith("[") or v.startswith("{")):
                        try:
                            import json
                            meta[k] = json.loads(v)
                        except Exception:
                            pass
                            
                formatted.append({
                    "id": ids[i],
                    "text": documents[i],
                    "metadata": meta,
                    "score": score
                })
        return formatted

    def delete_memory(self, memory_id: str):
        self._init_db()
        self.collection.delete(ids=[memory_id])
