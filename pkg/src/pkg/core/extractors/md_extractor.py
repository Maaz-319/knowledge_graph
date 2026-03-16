"""Markdown extractor for headings, links, and text content."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from pkg.core.extractors.base import BaseExtractor
from pkg.core.models import EdgeDraft, ExtractResult, NodeDraft


HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$", re.MULTILINE)
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^\)]+)\)")


class MarkdownExtractor(BaseExtractor):
    """Extract structure from markdown documents."""

    def can_handle(self, path: Path) -> bool:
        return path.suffix.lower() in {".md", ".markdown", ".mdx"} or path.name.lower().startswith("readme")

    def extract(self, file_path: Path) -> ExtractResult:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        nodes: list[NodeDraft] = []
        edges: list[EdgeDraft] = []
        chunks_meta: list[dict] = []

        file_node_id = f"node:file:{file_path.as_posix()}"
        nodes.append(
            NodeDraft(
                node_id=file_node_id,
                node_type="file",
                label=file_path.name,
                properties={"file_path": file_path.as_posix(), "language": "markdown"},
            )
        )

        for heading_match in HEADING_RE.finditer(text):
            level = len(heading_match.group(1))
            heading = heading_match.group(2).strip()
            hid = hashlib.sha256(f"{file_path}:{heading}:{heading_match.start()}".encode("utf-8")).hexdigest()
            heading_node_id = f"node:heading:{file_path.as_posix()}:{hid}"
            nodes.append(
                NodeDraft(
                    node_id=heading_node_id,
                    node_type="heading",
                    label=heading,
                    properties={
                        "level": level,
                        "file_path": file_path.as_posix(),
                        "line": text[: heading_match.start()].count("\n") + 1,
                    },
                )
            )
            edges.append(
                EdgeDraft(
                    edge_id=f"edge:defined_in:{heading_node_id}->{file_node_id}",
                    edge_type="defined_in",
                    source=heading_node_id,
                    target=file_node_id,
                )
            )
            chunks_meta.append({"heading": heading, "level": level})

        for link_match in LINK_RE.finditer(text):
            label = link_match.group(1)
            target = link_match.group(2)
            topic_node = f"node:topic:{hashlib.sha256(target.encode('utf-8')).hexdigest()[:16]}"
            nodes.append(
                NodeDraft(
                    node_id=topic_node,
                    node_type="topic",
                    label=label,
                    properties={"target": target, "file_path": file_path.as_posix()},
                )
            )
            edges.append(
                EdgeDraft(
                    edge_id=f"edge:mentions:{file_node_id}->{topic_node}",
                    edge_type="mentions",
                    source=file_node_id,
                    target=topic_node,
                    properties={"target": target},
                )
            )

        return ExtractResult(
            text=text,
            chunks_meta=chunks_meta,
            candidate_nodes=nodes,
            candidate_edges=edges,
            source_type="markdown",
            language="markdown",
        )
