import os
import abc
import logging
from typing import List, Optional, Tuple
from app.config.settings import settings

logger = logging.getLogger("app.vector_db.vector_store")

class BaseVectorStore(abc.ABC):
    """
    Abstract base class defining the standard interface for vector databases.
    """
    @abc.abstractmethod
    def add_memory(self, memory_id: str, vector: List[float], text: str, metadata: dict):
        """
        Index a single memory (content and metadata) with its embedding vector.
        """
        pass

    @abc.abstractmethod
    def add_memories(self, ids: List[str], vectors: List[List[float]], texts: List[str], metadatas: List[dict]):
        """
        Bulk index multiple memories.
        """
        pass

    @abc.abstractmethod
    def search(self, vector: List[float], user_id: int, limit: int = 5, filter_type: Optional[str] = None) -> List[dict]:
        """
        Perform semantic similarity search on the index.
        """
        pass

    @abc.abstractmethod
    def delete_memory(self, memory_id: str):
        """
        Delete a memory by its ID from the vector database index.
        """
        pass


class SimpleVectorStore(BaseVectorStore):
    """
    Pure Python zero-dependency vector store persisting vectors to a JSON file.
    Performs cosine similarity search using linear scan. Very fast for small/medium datasets.
    """
    def __init__(self, index_dir: str):
        self.index_dir = os.path.abspath(index_dir)
        self.index_path = os.path.join(self.index_dir, "simple_index.json")
        self.data = {"memories": {}}
        self._load()

    def _load(self):
        if os.path.exists(self.index_path):
            try:
                import json
                with open(self.index_path, "r", encoding="utf-8") as f:
                    self.data = json.load(f)
                logger.info(f"SimpleVectorStore: Loaded {len(self.data['memories'])} memories from {self.index_path}")
            except Exception as e:
                logger.error(f"SimpleVectorStore: Failed to load index from file: {e}")
                self.data = {"memories": {}}
        else:
            self.data = {"memories": {}}

    def _save(self):
        os.makedirs(self.index_dir, exist_ok=True)
        try:
            import json
            with open(self.index_path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"SimpleVectorStore: Failed to save index: {e}")

    def add_memory(self, memory_id: str, vector: List[float], text: str, metadata: dict):
        self.data["memories"][memory_id] = {
            "id": memory_id,
            "vector": vector,
            "text": text,
            "metadata": metadata
        }
        self._save()

    def add_memories(self, ids: List[str], vectors: List[List[float]], texts: List[str], metadatas: List[dict]):
        for i in range(len(ids)):
            self.data["memories"][ids[i]] = {
                "id": ids[i],
                "vector": vectors[i],
                "text": texts[i],
                "metadata": metadatas[i]
            }
        self._save()

    def search(self, vector: List[float], user_id: int, limit: int = 5, filter_type: Optional[str] = None) -> List[dict]:
        from ai_engine.vector_index.faiss import cosine_similarity
        results = []
        for m_id, item in self.data["memories"].items():
            item_meta = item.get("metadata", {})
            if item_meta.get("user_id") != user_id:
                continue
            if filter_type and item_meta.get("type") != filter_type:
                continue
                
            score = cosine_similarity(vector, item["vector"])
            results.append({
                "id": item["id"],
                "text": item["text"],
                "metadata": item["metadata"],
                "score": score
            })
            
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:limit]

    def delete_memory(self, memory_id: str):
        if memory_id in self.data["memories"]:
            del self.data["memories"][memory_id]
            self._save()


class FaissVectorStore(BaseVectorStore):
    """
    FAISS-based vector store that persists flat index and metadata mappings on disk.
    Supports index rebuild on deletions.
    """
    def __init__(self, index_dir: str):
        self.index_dir = os.path.abspath(index_dir)
        self.index_path = os.path.join(self.index_dir, "faiss_index.bin")
        self.metadata_path = os.path.join(self.index_dir, "faiss_metadata.json")
        self.index = None
        self.metadata = {}
        self._initialized = False

    def _init_faiss(self, dimensions: int = 384):
        if self._initialized:
            return
        try:
            import faiss
            import numpy as np
            import json
            
            os.makedirs(self.index_dir, exist_ok=True)
            
            if os.path.exists(self.index_path) and os.path.exists(self.metadata_path):
                self.index = faiss.read_index(self.index_path)
                with open(self.metadata_path, "r", encoding="utf-8") as f:
                    self.metadata = json.load(f)
                logger.info(f"FaissVectorStore: Loaded FAISS index ({self.index.ntotal} records) from {self.index_path}")
            else:
                self.index = faiss.IndexFlatIP(dimensions)
                self.metadata = {}
                logger.info(f"FaissVectorStore: Created new FlatIP index with dimensions {dimensions}")
            self._initialized = True
        except ImportError:
            logger.error("FaissVectorStore: FAISS library is not installed.")
            raise RuntimeError("FAISS library not installed. Please install 'faiss-cpu'.")
        except Exception as e:
            logger.error(f"FaissVectorStore: Failed to initialize: {e}")
            raise

    def add_memory(self, memory_id: str, vector: List[float], text: str, metadata: dict):
        self._init_faiss(len(vector))
        import numpy as np
        import json
        import faiss
        
        self.delete_memory(memory_id)
        
        # Normalize vector for cosine similarity
        norm_v = np.array(vector, dtype="float32")
        norm = np.linalg.norm(norm_v)
        if norm > 0:
            norm_v = norm_v / norm
            
        idx_pos = self.index.ntotal
        self.index.add(np.expand_dims(norm_v, axis=0))
        
        self.metadata[str(idx_pos)] = {
            "id": memory_id,
            "text": text,
            "metadata": metadata,
            "vector": vector
        }
        
        faiss.write_index(self.index, self.index_path)
        with open(self.metadata_path, "w", encoding="utf-8") as f:
            json.dump(self.metadata, f, ensure_ascii=False, indent=2)

    def add_memories(self, ids: List[str], vectors: List[List[float]], texts: List[str], metadatas: List[dict]):
        if not ids:
            return
        self._init_faiss(len(vectors[0]))
        import numpy as np
        import json
        import faiss
        
        for m_id in ids:
            self.delete_memory(m_id)
            
        norm_vectors = []
        for v in vectors:
            nv = np.array(v, dtype="float32")
            norm = np.linalg.norm(nv)
            if norm > 0:
                nv = nv / norm
            norm_vectors.append(nv)
            
        start_idx = self.index.ntotal
        self.index.add(np.array(norm_vectors, dtype="float32"))
        
        for i in range(len(ids)):
            idx_pos = start_idx + i
            self.metadata[str(idx_pos)] = {
                "id": ids[i],
                "text": texts[i],
                "metadata": metadatas[i],
                "vector": vectors[i]
            }
            
        faiss.write_index(self.index, self.index_path)
        with open(self.metadata_path, "w", encoding="utf-8") as f:
            json.dump(self.metadata, f, ensure_ascii=False, indent=2)

    def search(self, vector: List[float], user_id: int, limit: int = 5, filter_type: Optional[str] = None) -> List[dict]:
        self._init_faiss(len(vector))
        import numpy as np
        
        if self.index.ntotal == 0:
            return []
            
        norm_v = np.array(vector, dtype="float32")
        norm = np.linalg.norm(norm_v)
        if norm > 0:
            norm_v = norm_v / norm
            
        scores, indices = self.index.search(np.expand_dims(norm_v, axis=0), self.index.ntotal)
        
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:
                continue
            meta_item = self.metadata.get(str(idx))
            if not meta_item:
                continue
                
            item_meta = meta_item.get("metadata", {})
            if item_meta.get("user_id") != user_id:
                continue
            if filter_type and item_meta.get("type") != filter_type:
                continue
                
            results.append({
                "id": meta_item["id"],
                "text": meta_item["text"],
                "metadata": meta_item["metadata"],
                "score": float(score)
            })
            
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:limit]

    def delete_memory(self, memory_id: str):
        self._init_faiss()
        import json
        import numpy as np
        import faiss
        
        pos_to_del = None
        for pos, item in self.metadata.items():
            if item.get("id") == memory_id:
                pos_to_del = pos
                break
                
        if pos_to_del is None:
            return
            
        del self.metadata[pos_to_del]
        
        # Rebuild Flat IP index
        self.index = faiss.IndexFlatIP(self.index.d)
        new_metadata = {}
        
        vectors = []
        items = list(self.metadata.values())
        for idx_pos, item in enumerate(items):
            v = item["vector"]
            nv = np.array(v, dtype="float32")
            norm = np.linalg.norm(nv)
            if norm > 0:
                nv = nv / norm
            vectors.append(nv)
            new_metadata[str(idx_pos)] = item
            
        if vectors:
            self.index.add(np.array(vectors, dtype="float32"))
            
        self.metadata = new_metadata
        
        faiss.write_index(self.index, self.index_path)
        with open(self.metadata_path, "w", encoding="utf-8") as f:
            json.dump(self.metadata, f, ensure_ascii=False, indent=2)


def get_vector_store() -> BaseVectorStore:
    """
    Factory function to retrieve the configured Vector Store backend singleton/instance.
    """
    db_type = getattr(settings, "VECTOR_DB_TYPE", "file").lower()
    base_dir = getattr(settings, "VECTOR_DB_DIR", "vector_db")
    
    if db_type == "chroma":
        from vector_db.chroma_client import ChromaVectorStore
        persist_dir = os.path.abspath(os.path.join(base_dir, "chroma"))
        return ChromaVectorStore(persist_dir=persist_dir)
        
    elif db_type == "faiss":
        persist_dir = os.path.abspath(os.path.join(base_dir, "faiss"))
        return FaissVectorStore(index_dir=persist_dir)
        
    else:
        persist_dir = os.path.abspath(os.path.join(base_dir, "indexes"))
        return SimpleVectorStore(index_dir=persist_dir)
