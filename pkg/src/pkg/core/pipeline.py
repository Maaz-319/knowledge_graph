"""End-to-end orchestration for scan, index, graph build, and query."""

from __future__ import annotations

import logging
import time
from pathlib import Path
import json
from dataclasses import asdict

from pkg.core.chunker import chunk_text
from pkg.core.config import PkgConfig
from pkg.core.discovery import discover_files, read_pkgignore
from pkg.core.embedder import Embedder
from pkg.core.extractors import build_extractors
from pkg.core.graph_builder import GraphBuilder
from pkg.core.manifest import ManifestDB
from pkg.core.models import Chunk, EdgeDraft, NodeDraft
from pkg.core.rag import answer_query
from pkg.core.vector_store import build_vector_store


LOGGER = logging.getLogger(__name__)


class PipelineContext:
    """Runtime context with loaded core services."""

    def __init__(self, project_root: Path, config: PkgConfig) -> None:
        self.project_root = project_root
        self.config = config
        self.cache_dir = project_root / config.cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        self.manifest = ManifestDB(project_root / config.manifest_path)
        self.embedder = Embedder(model_name=config.embedding_model)
        self.vector_store = build_vector_store(
            config.vector_store,
            self.cache_dir,
            project_root / config.faiss_index_path,
        )
        self.graph_builder = GraphBuilder()

    def close(self) -> None:
        """Release persistent resources."""
        self.manifest.close()


def scan_files(project_root: Path, config: PkgConfig, paths: list[Path]) -> list[Path]:
    """Discover candidate files from provided roots."""
    ignore_patterns = read_pkgignore(project_root / config.ignore_file)
    discovered = discover_files(
        paths=paths,
        includes=config.includes,
        excludes=config.excludes + ignore_patterns,
        max_size_mb=config.max_file_size_mb,
        include_hidden=config.include_hidden,
        follow_symlinks=config.follow_symlinks,
    )
    return [meta.file_path for meta in discovered]


def index_files(
    context: PipelineContext,
    paths: list[Path],
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, int]:
    """Run extraction, chunking, embedding, vector upsert, and manifest updates."""
    extractors = build_extractors()
    all_chunks: list[Chunk] = []
    all_nodes: list[NodeDraft] = []
    all_edges: list[EdgeDraft] = []
    indexed_files = 0
    skipped_files = 0

    for path in paths:
        if (not force) and (not context.manifest.file_has_changed(path)):
            skipped_files += 1
            continue

        extractor = next((ext for ext in extractors if ext.can_handle(path)), None)
        if extractor is None:
            skipped_files += 1
            continue

        result = extractor.extract(path)
        chunks = chunk_text(
            text=result.text,
            file_path=path,
            source_type=result.source_type,
            language=result.language,
            target_tokens=context.config.chunk_target_tokens,
            overlap_tokens=context.config.chunk_overlap_tokens,
            mtime=int(path.stat().st_mtime),
        )
        for chunk in chunks:
            chunk.embedding_model = context.config.embedding_model

        if dry_run:
            LOGGER.info("Dry-run: prepared %d chunks for %s", len(chunks), path)
        else:
            indexed_files += 1
            all_nodes.extend(result.candidate_nodes)
            all_edges.extend(result.candidate_edges)
            context.manifest.register_file(path, indexed_at=int(time.time()))

            # Deduplicate only chunks for THIS file
            unique_chunks = {chunk.chunk_id: chunk for chunk in chunks}
            context.manifest.register_chunks(path, list(unique_chunks.values()))

            # Now extend the global list for embedding later
            all_chunks.extend(chunks)
        # else:
        #     indexed_files += 1
        #     all_chunks.extend(chunks)
        #     all_nodes.extend(result.candidate_nodes)
        #     all_edges.extend(result.candidate_edges)
        #     context.manifest.register_file(path, indexed_at=int(time.time()))            
        #     context.manifest.register_chunks(path, chunks)

    if dry_run:
        return {
            "indexed_files": indexed_files,
            "skipped_files": skipped_files,
            "chunks": 0,
            "nodes": 0,
            "edges": 0,
        }

    embeddings = context.embedder.embed_texts([chunk.text for chunk in all_chunks])
    context.vector_store.upsert(all_chunks, embeddings)
    context.vector_store.persist()
    context.manifest.register_nodes(all_nodes)

    context.graph_builder.build_graph(all_nodes, all_edges)
    context.graph_builder.add_defined_in_edges()

    cache_dir = context.project_root / context.config.cache_dir
    cache_dir.mkdir(parents=True, exist_ok=True)

    nodes_path = cache_dir / "nodes.json"
    edges_path = cache_dir / "edges.json"

    with open(nodes_path, "w", encoding="utf-8") as f:
        json.dump([asdict(node) for node in all_nodes], f, indent=2)

    with open(edges_path, "w", encoding="utf-8") as f:
        json.dump([asdict(edge) for edge in all_edges], f, indent=2)

    return {
        "indexed_files": indexed_files,
        "skipped_files": skipped_files,
        "chunks": len(all_chunks),
        "nodes": len(all_nodes),
        "edges": len(all_edges),
    }


# def build_graph(context: PipelineContext) -> dict[str, int]:
#     """Return graph statistics after graph construction stage."""
#     return context.graph_builder.graph_stats()
def build_graph(context: PipelineContext) -> dict[str, int]:
    """Load cached nodes/edges and rebuild graph."""

    cache_dir = context.project_root / context.config.cache_dir

    nodes_path = cache_dir / "nodes.json"
    edges_path = cache_dir / "edges.json"

    if not nodes_path.exists():
        return {"nodes_count": 0, "edges_count": 0}

    with open(nodes_path, encoding="utf-8") as f:
        nodes_raw = json.load(f)

    with open(edges_path, encoding="utf-8") as f:
        edges_raw = json.load(f)

    from pkg.core.models import NodeDraft, EdgeDraft

    nodes = [NodeDraft(**node) for node in nodes_raw]
    edges = [EdgeDraft(**edge) for edge in edges_raw]

    context.graph_builder.build_graph(nodes, edges)

    return {
        "nodes_count": len(nodes),
        "edges_count": len(edges),
    }


def query(context: PipelineContext, question: str, top_k: int, use_graph: bool) -> dict:
    """Execute hybrid query and return JSON-ready payload."""
    result = answer_query(
        query=question,
        embedder=context.embedder,
        vector_store=context.vector_store,
        graph_builder=context.graph_builder,
        top_k=top_k,
        use_graph=use_graph,
    )
    return {
        "answer": result.answer,
        "evidence": [chunk.to_dict() for chunk in result.evidence],
        "graph_facts": result.graph_facts,
    }
