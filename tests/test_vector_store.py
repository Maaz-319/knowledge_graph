import numpy as np

from pkg.core.models import Chunk
from pkg.core.vector_store import FaissVectorStore


def test_faiss_upsert_search(tmp_path) -> None:
    store = FaissVectorStore(tmp_path / "index.faiss")
    chunks = [
        Chunk(
            chunk_id="a",
            text="run tests with pytest",
            file_path="/tmp/a.md",
            start_line=1,
            end_line=1,
            source_type="markdown",
            language="markdown",
            metadata={},
        ),
        Chunk(
            chunk_id="b",
            text="deploy app with uvicorn",
            file_path="/tmp/b.md",
            start_line=1,
            end_line=1,
            source_type="markdown",
            language="markdown",
            metadata={},
        ),
    ]
    embeddings = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32)
    store.upsert(chunks, embeddings)

    q = np.array([1.0, 0.0], dtype=np.float32)
    results = store.search(q, top_k=1)
    assert results
    assert results[0].chunk.chunk_id == "a"
