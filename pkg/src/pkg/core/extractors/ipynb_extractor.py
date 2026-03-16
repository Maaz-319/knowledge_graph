"""Jupyter notebook extractor."""

from __future__ import annotations

import json
from pathlib import Path

from pkg.core.extractors.base import BaseExtractor
from pkg.core.models import EdgeDraft, ExtractResult, NodeDraft


class NotebookExtractor(BaseExtractor):
    """Extract markdown/code content from notebook cells."""

    def can_handle(self, path: Path) -> bool:
        return path.suffix.lower() == ".ipynb"

    def extract(self, file_path: Path) -> ExtractResult:
        raw = json.loads(file_path.read_text(encoding="utf-8", errors="ignore"))
        cells = raw.get("cells", [])

        text_parts: list[str] = []
        chunks_meta: list[dict] = []
        nodes: list[NodeDraft] = []
        edges: list[EdgeDraft] = []

        file_node_id = f"node:file:{file_path.as_posix()}"
        nodes.append(
            NodeDraft(
                node_id=file_node_id,
                node_type="file",
                label=file_path.name,
                properties={"file_path": file_path.as_posix(), "language": "notebook"},
            )
        )

        for index, cell in enumerate(cells):
            cell_type = cell.get("cell_type", "unknown")
            source = "".join(cell.get("source", []))
            text_parts.append(source)
            chunks_meta.append({"cell_index": index, "cell_type": cell_type})

            cell_node_id = f"node:cell:{file_path.as_posix()}:{index}"
            nodes.append(
                NodeDraft(
                    node_id=cell_node_id,
                    node_type="heading" if cell_type == "markdown" else "function",
                    label=f"cell_{index}",
                    properties={"file_path": file_path.as_posix(), "cell_type": cell_type},
                )
            )
            edges.append(
                EdgeDraft(
                    edge_id=f"edge:defined_in:{cell_node_id}->{file_node_id}",
                    edge_type="defined_in",
                    source=cell_node_id,
                    target=file_node_id,
                )
            )

        return ExtractResult(
            text="\n\n".join(text_parts),
            chunks_meta=chunks_meta,
            candidate_nodes=nodes,
            candidate_edges=edges,
            source_type="notebook",
            language="notebook",
        )
