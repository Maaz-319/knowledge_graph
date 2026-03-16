"""Search and query endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter, Request

from pkg.core.pipeline import query


router = APIRouter()


class SearchRequest(BaseModel):
    """Request payload for semantic search."""

    query: str = Field(..., min_length=1)
    top_k: int = Field(default=8, ge=1, le=50)


class QueryRequest(BaseModel):
    """Request payload for hybrid query endpoint."""

    query: str = Field(..., min_length=1)
    top_k: int = Field(default=8, ge=1, le=50)
    use_graph: bool = True


@router.post("/search")
def search(payload: SearchRequest, request: Request) -> dict:
    """Run semantic retrieval and return chunks with scores."""
    context = request.app.state.context
    qvec = context.embedder.embed_texts([payload.query], batch_size=1)[0]
    hits = context.vector_store.search(qvec, top_k=payload.top_k)
    return {
        "query": payload.query,
        "results": [
            {
                "score": hit.score,
                "chunk": hit.chunk.to_dict(),
            }
            for hit in hits
        ],
    }


@router.post("/query")
def query_endpoint(payload: QueryRequest, request: Request) -> dict:
    """Run hybrid retrieval and deterministic answer synthesis."""
    context = request.app.state.context
    return query(context, question=payload.query, top_k=payload.top_k, use_graph=payload.use_graph)
