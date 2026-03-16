"""PDF extractor using pypdf with per-page metadata."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from pkg.core.extractors.base import BaseExtractor
from pkg.core.models import EdgeDraft, ExtractResult, NodeDraft


class PdfExtractor(BaseExtractor):
    """Extract text from PDF files page-by-page."""

    def can_handle(self, path: Path) -> bool:
        return path.suffix.lower() == ".pdf"

    def extract(self, file_path: Path) -> ExtractResult:
        reader = PdfReader(str(file_path))
        page_texts: list[str] = []
        chunks_meta: list[dict] = []

        nodes: list[NodeDraft] = []
        edges: list[EdgeDraft] = []

        file_node_id = f"node:file:{file_path.as_posix()}"
        nodes.append(
            NodeDraft(
                node_id=file_node_id,
                node_type="file",
                label=file_path.name,
                properties={"file_path": file_path.as_posix(), "language": "pdf"},
            )
        )

        for i, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if not text.strip():
                continue
            page_texts.append(text)
            chunks_meta.append({"page": i})
            page_node_id = f"node:heading:{file_path.as_posix()}:page-{i}"
            nodes.append(
                NodeDraft(
                    node_id=page_node_id,
                    node_type="heading",
                    label=f"page_{i}",
                    properties={"file_path": file_path.as_posix(), "page": i},
                )
            )
            edges.append(
                EdgeDraft(
                    edge_id=f"edge:defined_in:{page_node_id}->{file_node_id}",
                    edge_type="defined_in",
                    source=page_node_id,
                    target=file_node_id,
                )
            )

        return ExtractResult(
            text="\n\n".join(page_texts),
            chunks_meta=chunks_meta,
            candidate_nodes=nodes,
            candidate_edges=edges,
            source_type="pdf",
            language="pdf",
        )
