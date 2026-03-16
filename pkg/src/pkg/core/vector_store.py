"""Vector store adapters for FAISS (default) and Chroma (optional)."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from pathlib import Path

import faiss
import numpy as np

from pkg.core.models import Chunk, RetrievalResult


class VectorStore(ABC):
    """Common vector store API for interchangeable adapters."""

    @abstractmethod
    def upsert(self, chunks: list[Chunk], embeddings: np.ndarray) -> None:
        """Insert or replace chunks and corresponding vectors."""

    @abstractmethod
    def search(self, query_embedding: np.ndarray, top_k: int = 10) -> list[RetrievalResult]:
        """Return top-k nearest chunks."""

    @abstractmethod
    def persist(self) -> None:
        """Persist vector state to disk."""


class FaissVectorStore(VectorStore):
    """Local FAISS index with metadata sidecar."""

    def __init__(self, index_path: Path) -> None:
        self.index_path = index_path
        self.meta_path = index_path.with_suffix(".meta.json")
        self.index: faiss.IndexFlatIP | None = None
        self.chunks: list[Chunk] = []
        self._load()

    def _load(self) -> None:
        """Load persisted index and chunk metadata if available."""
        if self.index_path.exists() and self.meta_path.exists():
            self.index = faiss.read_index(str(self.index_path))
            raw = json.loads(self.meta_path.read_text(encoding="utf-8"))
            self.chunks = [Chunk(**item) for item in raw]
            return
        self.index = None
        self.chunks = []

    def upsert(self, chunks: list[Chunk], embeddings: np.ndarray) -> None:
        """Rebuild flat index from provided chunks and embeddings."""
        if len(chunks) == 0:
            return
        dim = embeddings.shape[1]
        index = faiss.IndexFlatIP(dim)
        index.add(embeddings)
        self.index = index
        self.chunks = chunks

    def search(self, query_embedding: np.ndarray, top_k: int = 10) -> list[RetrievalResult]:
        """Run cosine-like similarity search using normalized vectors."""
        if self.index is None or len(self.chunks) == 0:
            return []
        query = query_embedding.astype(np.float32).reshape(1, -1)
        scores, ids = self.index.search(query, min(top_k, len(self.chunks)))
        results: list[RetrievalResult] = []
        for score, idx in zip(scores[0], ids[0], strict=False):
            if idx < 0:
                continue
            results.append(RetrievalResult(chunk=self.chunks[int(idx)], score=float(score)))
        return results

    def persist(self) -> None:
        """Persist FAISS index and sidecar metadata."""
        if self.index is None:
            return
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(self.index_path))
        payload = [chunk.to_dict() for chunk in self.chunks]
        self.meta_path.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")


class ChromaVectorStore(VectorStore):
    """Optional Chroma adapter using persistent local collection."""

    def __init__(self, persist_dir: Path, collection_name: str = "pkgb") -> None:
        import chromadb

        self.client = chromadb.PersistentClient(path=str(persist_dir))
        self.collection = self.client.get_or_create_collection(collection_name)

    def upsert(self, chunks: list[Chunk], embeddings: np.ndarray) -> None:
        """Upsert vectors and metadata to Chroma."""
        if not chunks:
            return
        ids = [chunk.chunk_id for chunk in chunks]
        documents = [chunk.text for chunk in chunks]
        metadatas = [
            {
                "file_path": chunk.file_path,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
                "source_type": chunk.source_type,
                "language": chunk.language,
            }
            for chunk in chunks
        ]
        self.collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings.tolist(),
        )

    def search(self, query_embedding: np.ndarray, top_k: int = 10) -> list[RetrievalResult]:
        """Search Chroma and map response into retrieval result shape."""
        response = self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=top_k,
            include=["documents", "metadatas", "distances", "ids"],
        )
        results: list[RetrievalResult] = []
        docs = response.get("documents", [[]])[0]
        metas = response.get("metadatas", [[]])[0]
        distances = response.get("distances", [[]])[0]
        ids = response.get("ids", [[]])[0]
        for doc, meta, distance, chunk_id in zip(docs, metas, distances, ids, strict=False):
            chunk = Chunk(
                chunk_id=chunk_id,
                text=doc,
                file_path=meta.get("file_path", ""),
                start_line=int(meta.get("start_line", 1)),
                end_line=int(meta.get("end_line", 1)),
                source_type=meta.get("source_type", "unknown"),
                language=meta.get("language", "unknown"),
                metadata={},
            )
            # Chroma returns distances, convert to similarity-like score.
            results.append(RetrievalResult(chunk=chunk, score=float(1.0 - distance)))
        return results

    def persist(self) -> None:
        """Chroma persists automatically via PersistentClient."""
        return


def build_vector_store(kind: str, cache_dir: Path, faiss_index_path: Path) -> VectorStore:
    """Factory for configured vector backend."""
    lowered = kind.lower().strip()
    if lowered == "chroma":
        return ChromaVectorStore(cache_dir / "chroma")
    return FaissVectorStore(faiss_index_path)
