"""Administrative endpoints for reindexing."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from pkg.core.pipeline import index_files, scan_files


router = APIRouter(prefix="/admin")


class ReindexRequest(BaseModel):
    """Payload for administrative reindex operation."""

    paths: list[str] = Field(default_factory=lambda: ["."])
    force: bool = False


@router.post("/reindex")
def reindex(payload: ReindexRequest, request: Request) -> dict:
    """Trigger reindex against provided source paths."""
    context = request.app.state.context
    roots = [Path(path).resolve() for path in payload.paths]
    candidates = scan_files(Path(".").resolve(), context.config, roots)
    stats = index_files(context, candidates, force=payload.force, dry_run=False)
    return {"ok": True, "stats": stats}
