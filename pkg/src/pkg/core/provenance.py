"""Provenance attachment helpers."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from pkg.core.models import Chunk, Provenance


def build_provenance(
    source_type: str,
    file_path: str,
    line_range: tuple[int, int] | None = None,
    commit_hash: str | None = None,
    author: str | None = None,
    tool_version: str = "0.1.0",
) -> Provenance:
    """Create a standard provenance object."""
    return Provenance(
        source_type=source_type,
        file_path=file_path,
        line_range=line_range,
        commit_hash=commit_hash,
        author=author,
        tool_version=tool_version,
    )


def attach_provenance(payload: dict[str, Any], evidence_chunks: Iterable[Chunk]) -> dict[str, Any]:
    """Attach provenance references from evidence chunks to a payload object."""
    refs: list[dict[str, Any]] = []
    for chunk in evidence_chunks:
        refs.append(
            {
                "chunk_id": chunk.chunk_id,
                "file_path": chunk.file_path,
                "line_range": [chunk.start_line, chunk.end_line],
                "source_type": chunk.source_type,
            }
        )
    payload["provenance"] = refs
    return payload
