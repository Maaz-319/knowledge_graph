"""Shared typed models for chunks, graph elements, and extractor results."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO8601 format."""
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class Provenance:
    """Provenance information attached to extracted artifacts."""

    source_type: str
    file_path: str
    line_range: tuple[int, int] | None = None
    commit_hash: str | None = None
    author: str | None = None
    timestamp: str = field(default_factory=utc_now_iso)
    tool_version: str = "0.1.0"


@dataclass(slots=True)
class Chunk:
    """Chunk of text prepared for embedding and retrieval."""

    chunk_id: str
    text: str
    file_path: str
    start_line: int
    end_line: int
    source_type: str
    language: str
    metadata: dict[str, Any] = field(default_factory=dict)
    embedding_model: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    provenance: Provenance | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert the chunk dataclass to a JSON-serializable dict."""
        payload = asdict(self)
        if self.provenance is None:
            payload["provenance"] = None
        return payload


@dataclass(slots=True)
class NodeDraft:
    """Intermediate graph node candidate produced by extractors."""

    node_id: str
    node_type: str
    label: str
    properties: dict[str, Any]
    evidence_chunks: list[str] = field(default_factory=list)


@dataclass(slots=True)
class EdgeDraft:
    """Intermediate graph edge candidate."""

    edge_id: str
    edge_type: str
    source: str
    target: str
    properties: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ExtractResult:
    """Standard extractor output contract for all source types."""

    text: str
    chunks_meta: list[dict[str, Any]]
    candidate_nodes: list[NodeDraft]
    candidate_edges: list[EdgeDraft]
    source_type: str
    language: str


@dataclass(slots=True)
class RetrievalResult:
    """One semantic search hit and its score."""

    chunk: Chunk
    score: float


@dataclass(slots=True)
class QueryAnswer:
    """RAG query response payload with citations."""

    answer: str
    evidence: list[Chunk]
    graph_facts: list[str]
