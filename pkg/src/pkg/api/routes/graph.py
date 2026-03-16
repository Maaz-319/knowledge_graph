"""Graph read endpoints for visualization UI."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request


router = APIRouter()


@router.get("/graph/node/{node_id}")
def get_node(node_id: str, request: Request) -> dict:
    """Return node details and neighboring edges."""
    context = request.app.state.context
    return context.graph_builder.node_details(node_id)


@router.get("/graph/subgraph")
def get_subgraph(request: Request, node: str = Query(...), depth: int = Query(2, ge=1, le=5)) -> dict:
    """Return a bounded neighborhood subgraph."""
    context = request.app.state.context
    return context.graph_builder.subgraph(node_id=node, depth=depth)
