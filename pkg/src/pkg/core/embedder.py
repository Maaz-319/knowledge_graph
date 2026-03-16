"""Embedding pipeline using sentence-transformers with chunk-level cache."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer


class Embedder:
    """Thin wrapper around sentence-transformers with local model execution."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2", device: str = "cpu") -> None:
        self.model_name = model_name
        self.device = device
        self.model = SentenceTransformer(model_name, device=device)

    def embed_texts(self, texts: list[str], batch_size: int = 64) -> np.ndarray:
        """Embed input texts as a normalized float32 numpy array."""
        if not texts:
            return np.zeros((0, 384), dtype=np.float32)
        vectors = self.model.encode(
            texts,
            batch_size=batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return vectors.astype(np.float32)


def save_embedding_cache(cache_path: Path, embeddings: dict[str, np.ndarray]) -> None:
    """Persist chunk embedding cache to a compressed npz file."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    serializable = {key: value for key, value in embeddings.items()}
    np.savez_compressed(cache_path, **serializable)


def load_embedding_cache(cache_path: Path) -> dict[str, np.ndarray]:
    """Load chunk embedding cache if present."""
    if not cache_path.exists():
        return {}
    loaded = np.load(cache_path)
    return {key: loaded[key] for key in loaded.files}
