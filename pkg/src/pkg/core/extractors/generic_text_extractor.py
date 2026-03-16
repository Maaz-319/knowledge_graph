"""Generic text extractor for broad code/text file coverage."""

from __future__ import annotations

import re
from pathlib import Path

from pkg.core.extractors.base import BaseExtractor
from pkg.core.models import EdgeDraft, ExtractResult, NodeDraft


SUPPORTED_SUFFIXES = {
    ".bat",
    ".cpp",
    ".css",
    ".h",
    ".json",
    ".md",
    ".mjs",
    ".py",
    ".ts",
    ".tsx",
    ".txt",
    ".xml",
}
SUPPORTED_FILENAMES = {"LICENSE"}

# Heuristic signature extraction for multiple languages without full AST parsers.
FUNCTION_PATTERNS = [
    re.compile(r"^\s*def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", re.MULTILINE),
    re.compile(r"^\s*function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", re.MULTILINE),
    re.compile(r"^\s*(?:export\s+)?(?:async\s+)?(?:const|let|var)\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\(", re.MULTILINE),
    re.compile(r"^\s*[A-Za-z_][A-Za-z0-9_:<>\*&\s]+\s+([A-Za-z_][A-Za-z0-9_]*)\s*\([^;]*\)\s*\{", re.MULTILINE),
]
CLASS_PATTERNS = [
    re.compile(r"^\s*class\s+([A-Za-z_][A-Za-z0-9_]*)", re.MULTILINE),
]


class GenericTextExtractor(BaseExtractor):
    """Fallback extractor for common text and code-like files."""

    def can_handle(self, path: Path) -> bool:
        return path.suffix.lower() in SUPPORTED_SUFFIXES or path.name in SUPPORTED_FILENAMES

    def extract(self, file_path: Path) -> ExtractResult:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        nodes: list[NodeDraft] = []
        edges: list[EdgeDraft] = []

        lang = self._language_for(file_path)
        file_node_id = f"node:file:{file_path.as_posix()}"
        nodes.append(
            NodeDraft(
                node_id=file_node_id,
                node_type="file",
                label=file_path.name,
                properties={"file_path": file_path.as_posix(), "language": lang},
            )
        )

        for name, lineno in self._find_symbols(text, FUNCTION_PATTERNS):
            fn_id = f"node:function:{file_path.as_posix()}:{name}:{lineno}"
            nodes.append(
                NodeDraft(
                    node_id=fn_id,
                    node_type="function",
                    label=name,
                    properties={
                        "file_path": file_path.as_posix(),
                        "language": lang,
                        "lines": [lineno, lineno],
                    },
                )
            )
            edges.append(
                EdgeDraft(
                    edge_id=f"edge:defined_in:{fn_id}->{file_node_id}",
                    edge_type="defined_in",
                    source=fn_id,
                    target=file_node_id,
                )
            )

        for name, lineno in self._find_symbols(text, CLASS_PATTERNS):
            class_id = f"node:class:{file_path.as_posix()}:{name}:{lineno}"
            nodes.append(
                NodeDraft(
                    node_id=class_id,
                    node_type="class",
                    label=name,
                    properties={
                        "file_path": file_path.as_posix(),
                        "language": lang,
                        "lines": [lineno, lineno],
                    },
                )
            )
            edges.append(
                EdgeDraft(
                    edge_id=f"edge:defined_in:{class_id}->{file_node_id}",
                    edge_type="defined_in",
                    source=class_id,
                    target=file_node_id,
                )
            )

        chunks_meta = [{"language": lang, "source": "generic_text_extractor"}]
        return ExtractResult(
            text=text,
            chunks_meta=chunks_meta,
            candidate_nodes=self._dedupe_nodes(nodes),
            candidate_edges=self._dedupe_edges(edges),
            source_type="generic_text",
            language=lang,
        )

    @staticmethod
    def _find_symbols(text: str, patterns: list[re.Pattern[str]]) -> list[tuple[str, int]]:
        found: list[tuple[str, int]] = []
        for pattern in patterns:
            for match in pattern.finditer(text):
                name = match.group(1)
                line = text[: match.start()].count("\n") + 1
                found.append((name, line))
        return found

    @staticmethod
    def _dedupe_nodes(nodes: list[NodeDraft]) -> list[NodeDraft]:
        unique: dict[str, NodeDraft] = {}
        for node in nodes:
            unique[node.node_id] = node
        return list(unique.values())

    @staticmethod
    def _dedupe_edges(edges: list[EdgeDraft]) -> list[EdgeDraft]:
        unique: dict[str, EdgeDraft] = {}
        for edge in edges:
            unique[edge.edge_id] = edge
        return list(unique.values())

    @staticmethod
    def _language_for(file_path: Path) -> str:
        if file_path.name == "LICENSE":
            return "text"
        suffix = file_path.suffix.lower().lstrip(".")
        return suffix or "text"
