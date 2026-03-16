import numpy as np

from pkg.core import embedder as embedder_mod


class _FakeModel:
    def __init__(self, *args, **kwargs) -> None:
        pass

    def encode(self, texts, **kwargs):
        return np.array([[float(i)] * 4 for i, _ in enumerate(texts)], dtype=np.float32)


def test_embedder_shape_and_cache(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(embedder_mod, "SentenceTransformer", _FakeModel)

    emb = embedder_mod.Embedder(model_name="all-MiniLM-L6-v2")
    vectors = emb.embed_texts(["one", "two"], batch_size=2)
    assert vectors.shape == (2, 4)

    cache_path = tmp_path / "embeddings.npz"
    embedder_mod.save_embedding_cache(cache_path, {"a": vectors[0], "b": vectors[1]})
    loaded = embedder_mod.load_embedding_cache(cache_path)
    assert set(loaded.keys()) == {"a", "b"}
