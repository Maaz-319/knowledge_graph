"""Code extractor with Python AST and lightweight JS/TS parsing fallback."""

from __future__ import annotations

import ast
import hashlib
import re
from pathlib import Path
import clang.cindex

from pkg.core.extractors.base import BaseExtractor
from pkg.core.models import EdgeDraft, ExtractResult, NodeDraft


SUPPORTED = {".py", ".js", ".ts", ".tsx", ".jsx", '.h', 'hpp', '.c', 'cpp'}
IMPORT_RE = re.compile(r"^\s*import\s+([\w\.\{\},\s\*]+)\s+from\s+[\"\']([^\"\']+)[\"\']", re.MULTILINE)
CALL_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(")


class CodeExtractor(BaseExtractor):
    """Extract symbols and relations from source code files."""

    def can_handle(self, path: Path) -> bool:
        return path.suffix.lower() in SUPPORTED

    def extract(self, file_path: Path) -> ExtractResult:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        suffix = file_path.suffix.lower()
        if suffix == ".py":
            return self._extract_python(file_path, text)
        return self._extract_jsts(file_path, text)

    def _extract_python(self, file_path: Path, text: str) -> ExtractResult:
        nodes: list[NodeDraft] = []
        edges: list[EdgeDraft] = []

        tree = ast.parse(text)
        module_node_id = f"node:module:{file_path.as_posix()}"
        nodes.append(
            NodeDraft(
                node_id=module_node_id,
                node_type="module",
                label=file_path.stem,
                properties={"file_path": file_path.as_posix(), "language": "python"},
            )
        )

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                class_id = f"node:class:{file_path.as_posix()}:{node.name}"
                nodes.append(
                    NodeDraft(
                        node_id=class_id,
                        node_type="class",
                        label=node.name,
                        properties={
                            "file_path": file_path.as_posix(),
                            "lines": [node.lineno, getattr(node, "end_lineno", node.lineno)],
                            "docstring": ast.get_docstring(node) or "",
                            "language": "python",
                        },
                    )
                )
                edges.append(
                    EdgeDraft(
                        edge_id=f"edge:defined_in:{class_id}->{module_node_id}",
                        edge_type="defined_in",
                        source=class_id,
                        target=module_node_id,
                    )
                )
            elif isinstance(node, ast.FunctionDef):
                fn_id = f"node:function:{file_path.as_posix()}:{node.name}"
                args = [arg.arg for arg in node.args.args]
                signature = f"def {node.name}({', '.join(args)})"
                nodes.append(
                    NodeDraft(
                        node_id=fn_id,
                        node_type="function",
                        label=node.name,
                        properties={
                            "signature": signature,
                            "file_path": file_path.as_posix(),
                            "lines": [node.lineno, getattr(node, "end_lineno", node.lineno)],
                            "docstring": ast.get_docstring(node) or "",
                            "language": "python",
                        },
                    )
                )
                edges.append(
                    EdgeDraft(
                        edge_id=f"edge:defined_in:{fn_id}->{module_node_id}",
                        edge_type="defined_in",
                        source=fn_id,
                        target=module_node_id,
                    )
                )

            elif isinstance(node, ast.Import):
                for alias in node.names:
                    import_node = f"node:module:{alias.name}"
                    nodes.append(
                        NodeDraft(
                            node_id=import_node,
                            node_type="module",
                            label=alias.name,
                            properties={"language": "python", "external": True},
                        )
                    )
                    edges.append(
                        EdgeDraft(
                            edge_id=f"edge:imports:{module_node_id}->{import_node}",
                            edge_type="imports",
                            source=module_node_id,
                            target=import_node,
                        )
                    )

            elif isinstance(node, ast.ImportFrom):
                module = node.module or "unknown"
                import_node = f"node:module:{module}"
                nodes.append(
                    NodeDraft(
                        node_id=import_node,
                        node_type="module",
                        label=module,
                        properties={"language": "python", "external": True},
                    )
                )
                edges.append(
                    EdgeDraft(
                        edge_id=f"edge:imports:{module_node_id}->{import_node}",
                        edge_type="imports",
                        source=module_node_id,
                        target=import_node,
                    )
                )

            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    called = node.func.id
                    call_node = f"node:function:unknown:{called}"
                    nodes.append(
                        NodeDraft(
                            node_id=call_node,
                            node_type="function",
                            label=called,
                            properties={"external": True, "language": "python"},
                        )
                    )
                    edges.append(
                        EdgeDraft(
                            edge_id=f"edge:calls:{module_node_id}->{call_node}:{node.lineno}",
                            edge_type="calls",
                            source=module_node_id,
                            target=call_node,
                            properties={"line": node.lineno},
                        )
                    )

        return ExtractResult(
            text=text,
            chunks_meta=[{"language": "python"}],
            candidate_nodes=self._dedupe_nodes(nodes),
            candidate_edges=self._dedupe_edges(edges),
            source_type="code",
            language="python",
        )

    def _extract_jsts(self, file_path: Path, text: str) -> ExtractResult:
        nodes: list[NodeDraft] = []
        edges: list[EdgeDraft] = []
        module_node_id = f"node:module:{file_path.as_posix()}"
        nodes.append(
            NodeDraft(
                node_id=module_node_id,
                node_type="module",
                label=file_path.stem,
                properties={"file_path": file_path.as_posix(), "language": file_path.suffix.lstrip('.')},
            )
        )

        for match in IMPORT_RE.finditer(text):
            imported = match.group(2)
            import_id = f"node:module:{imported}"
            nodes.append(
                NodeDraft(
                    node_id=import_id,
                    node_type="module",
                    label=imported,
                    properties={"external": True},
                )
            )
            edges.append(
                EdgeDraft(
                    edge_id=f"edge:imports:{module_node_id}->{import_id}",
                    edge_type="imports",
                    source=module_node_id,
                    target=import_id,
                )
            )

        # This fallback uses regex-based call hints when AST parser is unavailable.
        for match in CALL_RE.finditer(text):
            called = match.group(1)
            if called in {"if", "for", "while", "switch", "return", "function"}:
                continue
            call_id = f"node:function:unknown:{hashlib.sha256(called.encode('utf-8')).hexdigest()[:12]}"
            nodes.append(
                NodeDraft(
                    node_id=call_id,
                    node_type="function",
                    label=called,
                    properties={"external": True},
                )
            )
            edges.append(
                EdgeDraft(
                    edge_id=f"edge:calls:{module_node_id}->{call_id}:{match.start()}",
                    edge_type="calls",
                    source=module_node_id,
                    target=call_id,
                )
            )

        return ExtractResult(
            text=text,
            chunks_meta=[{"language": file_path.suffix.lstrip('.') or "code"}],
            candidate_nodes=self._dedupe_nodes(nodes),
            candidate_edges=self._dedupe_edges(edges),
            source_type="code",
            language=file_path.suffix.lstrip("."),
        )
    
    def _extract_cpp(self, file_path: Path, text: str) -> ExtractResult:
        """Parse C/C++ code using libclang."""
        nodes: list[NodeDraft] = []
        edges: list[EdgeDraft] = []

        # Parse the C/C++ source file using libclang
        translation_unit = clang.cindex.Index.create().parse(str(file_path))

        module_node_id = f"node:module:{file_path.as_posix()}"
        nodes.append(
            NodeDraft(
                node_id=module_node_id,
                node_type="module",
                label=file_path.stem,
                properties={"file_path": file_path.as_posix(), "language": "cpp"},
            )
        )

        # Walk through the AST to extract functions, classes, and variables
        self._extract_nodes_and_edges(translation_unit.cursor, nodes, edges, file_path)

        return ExtractResult(
            text=text,
            chunks_meta=[{"language": "cpp"}],
            candidate_nodes=self._dedupe_nodes(nodes),
            candidate_edges=self._dedupe_edges(edges),
            source_type="code",
            language="cpp",
        )
    def _extract_nodes_and_edges(self, cursor, nodes: list[NodeDraft], edges: list[EdgeDraft], file_path: Path):
        """Recursively walk through the AST and extract functions, classes, and variables."""
        if cursor.kind == clang.cindex.CursorKind.FUNCTION_DECL:
            fn_node = NodeDraft(
                node_id=f"node:function:{file_path.stem}:{cursor.spelling}",
                node_type="function",
                label=cursor.spelling,
                properties={"file_path": file_path.as_posix(), "signature": cursor.spelling, "language": "cpp"},
            )
            nodes.append(fn_node)
            edges.append(
                EdgeDraft(
                    edge_id=f"edge:defined_in:{fn_node.node_id}",
                    edge_type="defined_in",
                    source=fn_node.node_id,
                    target=f"node:module:{file_path.stem}",
                )
            )

        elif cursor.kind == clang.cindex.CursorKind.CLASS_DECL:
            class_node = NodeDraft(
                node_id=f"node:class:{file_path.stem}:{cursor.spelling}",
                node_type="class",
                label=cursor.spelling,
                properties={"file_path": file_path.as_posix(), "language": "cpp"},
            )
            nodes.append(class_node)
            edges.append(
                EdgeDraft(
                    edge_id=f"edge:defined_in:{class_node.node_id}",
                    edge_type="defined_in",
                    source=class_node.node_id,
                    target=f"node:module:{file_path.stem}",
                )
            )

        elif cursor.kind == clang.cindex.CursorKind.VAR_DECL:
            var_node = NodeDraft(
                node_id=f"node:variable:{file_path.stem}:{cursor.spelling}",
                node_type="variable",
                label=cursor.spelling,
                properties={"file_path": file_path.as_posix(), "language": "cpp"},
            )
            nodes.append(var_node)
            edges.append(
                EdgeDraft(
                    edge_id=f"edge:declares:{var_node.node_id}",
                    edge_type="declares",
                    source=var_node.node_id,
                    target=f"node:module:{file_path.stem}",
                )
            )

        # Recursively process child cursors
        for child in cursor.get_children():
            self._extract_nodes_and_edges(child, nodes, edges, file_path)

    @staticmethod
    def _dedupe_nodes(nodes: list[NodeDraft]) -> list[NodeDraft]:
        seen: dict[str, NodeDraft] = {}
        for node in nodes:
            seen[node.node_id] = node
        return list(seen.values())

    @staticmethod
    def _dedupe_edges(edges: list[EdgeDraft]) -> list[EdgeDraft]:
        seen: dict[str, EdgeDraft] = {}
        for edge in edges:
            seen[edge.edge_id] = edge
        return list(seen.values())
