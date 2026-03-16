"""Knowledge graph construction and export utilities."""

from __future__ import annotations

import csv
from pathlib import Path

import networkx as nx

from pkg.core.models import EdgeDraft, NodeDraft


class GraphBuilder:
    """Build and query a typed directed graph for PKGB entities."""

    def __init__(self) -> None:
        self.graph = nx.DiGraph()

    def build_graph(self, candidate_nodes: list[NodeDraft], candidate_edges: list[EdgeDraft]) -> nx.DiGraph:
        """Populate NetworkX graph from extracted node and edge drafts."""
        self.graph.clear()
        for node in candidate_nodes:
            self.graph.add_node(node.node_id, type=node.node_type, label=node.label, **node.properties)
        for edge in candidate_edges:
            self.graph.add_edge(edge.source, edge.target, type=edge.edge_type, **edge.properties)
        return self.graph

    def add_defined_in_edges(self) -> None:
        """Add defined_in edges for nodes that contain file_path property."""
        for node_id, attrs in list(self.graph.nodes(data=True)):
            file_path = attrs.get("file_path")
            node_type = attrs.get("type")
            if not file_path or node_type == "file":
                continue
            file_node = f"node:file:{file_path}"
            if file_node not in self.graph:
                self.graph.add_node(file_node, type="file", label=Path(file_path).name, file_path=file_path)
            self.graph.add_edge(node_id, file_node, type="defined_in")

    def graph_stats(self) -> dict[str, int]:
        """Return basic graph counts."""
        return {
            "nodes_count": self.graph.number_of_nodes(),
            "edges_count": self.graph.number_of_edges(),
        }

    def node_details(self, node_id: str) -> dict:
        """Return node and neighborhood details for API responses."""
        if node_id not in self.graph:
            return {"node": None, "neighbors": []}
        node = self.graph.nodes[node_id]
        neighbors = []
        for target in self.graph.successors(node_id):
            edge = self.graph.get_edge_data(node_id, target) or {}
            neighbors.append({"node_id": target, "edge": edge})
        for source in self.graph.predecessors(node_id):
            edge = self.graph.get_edge_data(source, node_id) or {}
            neighbors.append({"node_id": source, "edge": edge})
        return {"node_id": node_id, "node": dict(node), "neighbors": neighbors}

    def subgraph(self, node_id: str, depth: int = 2) -> dict:
        """Return a BFS neighborhood subgraph in JSON serializable form."""
        if node_id not in self.graph:
            return {"nodes": [], "edges": []}
        visited = {node_id}
        frontier = {node_id}
        for _ in range(depth):
            next_frontier = set()
            for current in frontier:
                next_frontier.update(self.graph.successors(current))
                next_frontier.update(self.graph.predecessors(current))
            frontier = next_frontier - visited
            visited.update(frontier)

        nodes = [{"id": nid, **dict(self.graph.nodes[nid])} for nid in visited]
        edges = []
        for source, target, attrs in self.graph.edges(data=True):
            if source in visited and target in visited:
                edges.append({"source": source, "target": target, **dict(attrs)})
        return {"nodes": nodes, "edges": edges}

    def export_graphml(self, path: Path) -> None:
        """Export graph as GraphML for portability."""
        path.parent.mkdir(parents=True, exist_ok=True)
        nx.write_graphml(self.graph, path)

    def export_to_neo4j(self, out_dir: Path) -> tuple[Path, Path]:
        """Export nodes and edges as CSV files for Neo4j bulk import."""
        out_dir.mkdir(parents=True, exist_ok=True)
        nodes_path = out_dir / "nodes.csv"
        edges_path = out_dir / "edges.csv"

        with nodes_path.open("w", encoding="utf-8", newline="") as nf:
            writer = csv.writer(nf)
            writer.writerow(["node_id", "type", "label", "properties"])
            for node_id, attrs in self.graph.nodes(data=True):
                writer.writerow([node_id, attrs.get("type", ""), attrs.get("label", ""), str(dict(attrs))])

        with edges_path.open("w", encoding="utf-8", newline="") as ef:
            writer = csv.writer(ef)
            writer.writerow(["source", "target", "type", "properties"])
            for source, target, attrs in self.graph.edges(data=True):
                writer.writerow([source, target, attrs.get("type", ""), str(dict(attrs))])

        return nodes_path, edges_path
