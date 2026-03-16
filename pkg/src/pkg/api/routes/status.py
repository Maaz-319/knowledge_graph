"""Status and metrics endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request


router = APIRouter()


@router.get("/status")
def status(request: Request) -> dict:
    """Return service and graph status."""
    context = request.app.state.context
    graph_stats = context.graph_builder.graph_stats()
    return {
        "ok": True,
        "vector_store": context.config.vector_store,
        "embedding_model": context.config.embedding_model,
        "graph": graph_stats,
    }


@router.get("/metrics")
def metrics(request: Request) -> dict:
    """Simple JSON metrics endpoint for local monitoring."""
    context = request.app.state.context
    stats = context.graph_builder.graph_stats()
    return {
        "nodes_count": stats.get("nodes_count", 0),
        "edges_count": stats.get("edges_count", 0),
        "vectors_count": len(getattr(context.vector_store, "chunks", [])),
    }
