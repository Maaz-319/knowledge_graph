from pathlib import Path

import numpy as np

from pkg.core.config import PkgConfig
from pkg.core.logging_utils import configure_logging
from pkg.core.pipeline import PipelineContext, index_files, query, scan_files


class _FakeEmbedder:
    def __init__(self) -> None:
        self.model_name = "all-MiniLM-L6-v2"

    def embed_texts(self, texts, batch_size=64):
        # Deterministic tiny vectors for fast tests.
        return np.array([[float(len(text) % 7), 1.0] for text in texts], dtype=np.float32)


def test_e2e_scan_index_query(tmp_path: Path) -> None:
    project_root = tmp_path
    src = project_root / "src"
    src.mkdir(parents=True, exist_ok=True)
    (src / "README.md").write_text("# Install\nRun tests with pytest.", encoding="utf-8")
    (src / "app.py").write_text("def run_tests():\n    return 'pytest'\n", encoding="utf-8")

    config = PkgConfig(
        project_root=str(project_root),
        includes=["**/*.md", "**/*.py"],
        excludes=[],
        max_file_size_mb=5,
        cache_dir=".pkg_cache",
        manifest_path=".pkg_cache/manifest.sqlite",
        faiss_index_path=".pkg_cache/faiss.index",
    )

    configure_logging(project_root / config.cache_dir)
    context = PipelineContext(project_root=project_root, config=config)
    context.embedder = _FakeEmbedder()  # type: ignore[assignment]

    try:
        candidates = scan_files(project_root, config, [src])
        stats = index_files(context, candidates, force=True, dry_run=False)
        assert stats["chunks"] > 0

        response = query(context, question="How do I run tests?", top_k=4, use_graph=True)
        assert "answer" in response
        assert isinstance(response["evidence"], list)
    finally:
        context.close()
