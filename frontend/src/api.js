const API_BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8080";

export async function fetchStatus() {
  const res = await fetch(`${API_BASE}/status`);
  return res.json();
}

export async function searchSemantic(query, topK = 8) {
  const res = await fetch(`${API_BASE}/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, top_k: topK }),
  });
  return res.json();
}

export async function queryAnswer(query, topK = 8, useGraph = true) {
  const res = await fetch(`${API_BASE}/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, top_k: topK, use_graph: useGraph }),
  });
  return res.json();
}

export async function loadSubgraph(node, depth = 2) {
  const params = new URLSearchParams({ node, depth: String(depth) });
  const res = await fetch(`${API_BASE}/graph/subgraph?${params.toString()}`);
  return res.json();
}
