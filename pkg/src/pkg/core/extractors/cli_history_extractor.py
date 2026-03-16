"""CLI history extractor for shell command knowledge."""

from __future__ import annotations

from pathlib import Path

from pkg.core.extractors.base import BaseExtractor
from pkg.core.models import EdgeDraft, ExtractResult, NodeDraft


HISTORY_NAMES = {".bash_history", ".zsh_history", ".pwsh_history", "history.txt"}


class CliHistoryExtractor(BaseExtractor):
    """Extract command sequences from shell history files."""

    def can_handle(self, path: Path) -> bool:
        return path.name.lower() in HISTORY_NAMES

    def extract(self, file_path: Path) -> ExtractResult:
        lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()

        commands: list[str] = []
        chunks_meta: list[dict] = []
        nodes: list[NodeDraft] = []
        edges: list[EdgeDraft] = []

        history_node = f"node:file:{file_path.as_posix()}"
        nodes.append(
            NodeDraft(
                node_id=history_node,
                node_type="file",
                label=file_path.name,
                properties={"file_path": file_path.as_posix(), "language": "shell"},
            )
        )

        for idx, line in enumerate(lines, start=1):
            cmd = line.strip()
            if not cmd:
                continue
            if len(cmd) > 4096:
                cmd = cmd[:4096]
            commands.append(cmd)
            chunks_meta.append({"line": idx, "command": cmd})

            command_label = cmd.split()[0]
            command_node = f"node:command:{command_label}"
            nodes.append(
                NodeDraft(
                    node_id=command_node,
                    node_type="command",
                    label=command_label,
                    properties={"file_path": file_path.as_posix(), "line": idx},
                )
            )
            edges.append(
                EdgeDraft(
                    edge_id=f"edge:mentions:{history_node}->{command_node}:{idx}",
                    edge_type="mentions",
                    source=history_node,
                    target=command_node,
                    properties={"line": idx},
                )
            )

        return ExtractResult(
            text="\n".join(commands),
            chunks_meta=chunks_meta,
            candidate_nodes=list({node.node_id: node for node in nodes}.values()),
            candidate_edges=edges,
            source_type="cli_history",
            language="shell",
        )
