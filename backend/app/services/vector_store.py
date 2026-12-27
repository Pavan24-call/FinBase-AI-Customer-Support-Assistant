"""Lightweight persistent vector store backed by NumPy and JSON (fits in 512 MB RAM)."""

import json
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from app.config import COLLECTION_NAME, VECTOR_DB_PATH


class VectorStore:
    """Stores normalized embeddings in vectors.npy and chunk metadata in records.json."""

    def __init__(
        self,
        persist_dir: Path = VECTOR_DB_PATH,
        collection_name: str = COLLECTION_NAME,
    ):
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name

        self.vectors_path = self.persist_dir / "vectors.npy"
        self.records_path = self.persist_dir / "records.json"
        self._lock = threading.Lock()

        self._records: List[Dict[str, Any]] = []
        self._vectors: Optional[np.ndarray] = None
        self._load()

    def _load(self) -> None:
        """Load saved records and embedding matrix from disk if they exist."""
        if self.records_path.is_file() and self.vectors_path.is_file():
            with open(self.records_path, "r", encoding="utf-8") as f:
                self._records = json.load(f)
            self._vectors = np.load(self.vectors_path).astype(np.float32)
            if len(self._records) != len(self._vectors):
                self._records = []
                self._vectors = None
        else:
            self._records = []
            self._vectors = None

    def _save(self) -> None:
        """Persist current records and normalized vectors to disk."""
        with open(self.records_path, "w", encoding="utf-8") as f:
            json.dump(self._records, f, ensure_ascii=False)
        if self._vectors is not None and len(self._vectors) > 0:
            np.save(self.vectors_path, self._vectors.astype(np.float32))
        elif self.vectors_path.is_file():
            self.vectors_path.unlink()

    def count(self) -> int:
        """Return total number of stored chunks."""
        return len(self._records)

    def get_indexed_hash(self, source: str) -> Optional[str]:
        """Return the stored file hash for a PDF if it has already been indexed."""
        for rec in self._records:
            meta = rec.get("metadata") or {}
            if meta.get("source") == source:
                return meta.get("file_hash") or None
        return None

    def delete_document(self, source: str) -> None:
        """Remove all existing chunks belonging to a PDF before re-indexing."""
        with self._lock:
            keep_indices = [
                i
                for i, rec in enumerate(self._records)
                if (rec.get("metadata") or {}).get("source") != source
            ]
            if len(keep_indices) == len(self._records):
                return

            self._records = [self._records[i] for i in keep_indices]
            if self._vectors is not None and keep_indices:
                self._vectors = self._vectors[keep_indices]
            else:
                self._vectors = None
            self._save()

    def add_chunks(
        self, chunks: List[Dict[str, Any]], embeddings: List[List[float]]
    ) -> None:
        """Insert or update chunks and their normalized embeddings."""
        if not chunks:
            return
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings must have the same length")

        new_matrix = np.asarray(embeddings, dtype=np.float32)
        # Ensure rows are unit-normalized for cosine similarity via dot product
        norms = np.linalg.norm(new_matrix, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        new_matrix = new_matrix / norms

        with self._lock:
            id_to_index = {rec["id"]: idx for idx, rec in enumerate(self._records)}
            append_records: List[Dict[str, Any]] = []
            append_vectors: List[np.ndarray] = []

            for chunk, vec in zip(chunks, new_matrix):
                record = {
                    "id": chunk["id"],
                    "text": chunk["text"],
                    "metadata": chunk["metadata"],
                }
                if chunk["id"] in id_to_index:
                    idx = id_to_index[chunk["id"]]
                    self._records[idx] = record
                    if self._vectors is not None:
                        self._vectors[idx] = vec
                else:
                    append_records.append(record)
                    append_vectors.append(vec)

            if append_records:
                self._records.extend(append_records)
                added = np.vstack(append_vectors).astype(np.float32)
                if self._vectors is None or len(self._vectors) == 0:
                    self._vectors = added
                else:
                    self._vectors = np.vstack([self._vectors, added])

            self._save()

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 4,
        category_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Run a cosine similarity search and return matches with distance scores."""
        if not self._records or self._vectors is None:
            return []

        if category_filter:
            candidate_indices = [
                i
                for i, rec in enumerate(self._records)
                if (rec.get("metadata") or {}).get("category") == category_filter
            ]
        else:
            candidate_indices = list(range(len(self._records)))

        if not candidate_indices:
            return []

        q_vec = np.asarray(query_embedding, dtype=np.float32)
        q_norm = float(np.linalg.norm(q_vec))
        if q_norm > 0.0:
            q_vec = q_vec / q_norm

        matrix = self._vectors[candidate_indices]
        similarities = matrix @ q_vec

        k = min(top_k, len(candidate_indices))
        top_local = np.argsort(similarities)[::-1][:k]

        matches: List[Dict[str, Any]] = []
        for local_idx in top_local:
            global_idx = candidate_indices[int(local_idx)]
            rec = self._records[global_idx]
            similarity = float(similarities[int(local_idx)])
            distance = max(0.0, min(2.0, 1.0 - similarity))
            matches.append(
                {
                    "id": rec["id"],
                    "text": rec["text"],
                    "metadata": rec.get("metadata") or {},
                    "distance": round(distance, 4),
                    "score": round(max(0.0, min(1.0, similarity)), 4),
                }
            )

        return matches
