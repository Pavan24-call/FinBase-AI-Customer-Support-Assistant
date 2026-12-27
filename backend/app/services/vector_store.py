"""ChromaDB wrapper for storing and searching document embeddings locally."""

from pathlib import Path
from typing import List, Dict, Any, Optional

import chromadb

from app.config import VECTOR_DB_PATH, COLLECTION_NAME


class VectorStore:
    """Persistent ChromaDB collection with simple hash-based duplicate avoidance."""

    def __init__(
        self,
        persist_dir: Path = VECTOR_DB_PATH,
        collection_name: str = COLLECTION_NAME,
    ):
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name

        self.client = chromadb.PersistentClient(path=str(self.persist_dir))
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def count(self) -> int:
        """Return total number of stored chunks."""
        return self.collection.count()

    def get_indexed_hash(self, source: str) -> Optional[str]:
        """Return the stored file hash for a PDF if it has already been indexed."""
        result = self.collection.get(
            where={"source": source},
            include=["metadatas"],
            limit=1,
        )
        metadatas = result.get("metadatas") or []
        if metadatas and isinstance(metadatas[0], dict):
            return metadatas[0].get("file_hash") or None
        return None

    def delete_document(self, source: str) -> None:
        """Remove all existing chunks belonging to a PDF before re-indexing."""
        self.collection.delete(where={"source": source})

    def add_chunks(self, chunks: List[Dict[str, Any]], embeddings: List[List[float]]) -> None:
        """Insert chunks and their embeddings in small batches."""
        if not chunks:
            return

        batch_size = 100
        for start in range(0, len(chunks), batch_size):
            batch_chunks = chunks[start : start + batch_size]
            batch_embeddings = embeddings[start : start + batch_size]

            self.collection.upsert(
                ids=[c["id"] for c in batch_chunks],
                documents=[c["text"] for c in batch_chunks],
                embeddings=batch_embeddings,
                metadatas=[c["metadata"] for c in batch_chunks],
            )

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 4,
        category_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Run a cosine similarity search and return matches with distance scores."""
        if self.count() == 0:
            return []

        query_kwargs: Dict[str, Any] = {
            "query_embeddings": [query_embedding],
            "n_results": min(top_k, self.count()),
            "include": ["documents", "metadatas", "distances"],
        }
        if category_filter:
            query_kwargs["where"] = {"category": category_filter}

        results = self.collection.query(**query_kwargs)

        documents = (results.get("documents") or [[]])[0]
        metadatas = (results.get("metadatas") or [[]])[0]
        distances = (results.get("distances") or [[]])[0]
        ids = (results.get("ids") or [[]])[0]

        matches: List[Dict[str, Any]] = []
        for idx, doc_text in enumerate(documents):
            distance = float(distances[idx])
            # Convert cosine distance (0..2) into a friendlier 0..1 similarity score
            similarity = max(0.0, min(1.0, 1.0 - distance))
            matches.append(
                {
                    "id": ids[idx],
                    "text": doc_text,
                    "metadata": metadatas[idx] or {},
                    "distance": round(distance, 4),
                    "score": round(similarity, 4),
                }
            )

        return matches
