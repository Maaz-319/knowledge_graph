"""Hybrid retrieval and deterministic QA synthesis."""

from __future__ import annotations

from collections import defaultdict

from pkg.core.embedder import Embedder
from pkg.core.graph_builder import GraphBuilder
from pkg.core.models import QueryAnswer
from pkg.core.vector_store import VectorStore


def _format_citation(file_path: str, start: int, end: int) -> str:
    return f"[{file_path}:{start}-{end}]"


def answer_query(
    query: str,
    embedder: Embedder,
    vector_store: VectorStore,
    graph_builder: GraphBuilder,
    top_k: int = 8,
    use_graph: bool = True,
) -> QueryAnswer:
    """Execute hybrid retrieval and return citation-rich deterministic response."""
    query_vector = embedder.embed_texts([query], batch_size=1)[0]
    hits = vector_store.search(query_vector, top_k=top_k)

    evidence = [hit.chunk for hit in hits]
    graph_facts: list[str] = []

    if use_graph:
        node_hits: dict[str, int] = defaultdict(int)
        for chunk in evidence:
            chunk_text = chunk.text.lower()
            for node_id, attrs in graph_builder.graph.nodes(data=True):
                label = str(attrs.get("label", "")).lower()
                if label and label in chunk_text:
                    node_hits[node_id] += 1

        for node_id, _weight in sorted(node_hits.items(), key=lambda item: item[1], reverse=True)[:10]:
            details = graph_builder.node_details(node_id)
            for neighbor in details.get("neighbors", [])[:2]:
                edge_type = neighbor.get("edge", {}).get("type", "related_to")
                graph_facts.append(f"{node_id} {edge_type} {neighbor.get('node_id')}")

    if not evidence:
        answer = "No relevant evidence was found in the local index."
        return QueryAnswer(answer=answer, evidence=[], graph_facts=[])

    evidence_lines = []
    for chunk in evidence[:5]:
        citation = _format_citation(chunk.file_path, chunk.start_line, chunk.end_line)
        summary = chunk.text[:180].replace("\n", " ")
        evidence_lines.append(f"- {summary} {citation}")

    answer_parts = [
        "I found relevant local evidence and synthesized a concise answer:",
        *evidence_lines,
    ]
    if graph_facts:
        answer_parts.append("Graph facts:")
        answer_parts.extend(f"- {fact}" for fact in graph_facts[:6])

    answer = "\n".join(answer_parts)
    return QueryAnswer(answer=answer, evidence=evidence, graph_facts=graph_facts)
