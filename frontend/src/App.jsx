import { useEffect, useState } from "react";
import { fetchStatus, loadSubgraph, searchSemantic } from "./api";
import SearchPanel from "./components/SearchPanel";
import ChunkViewer from "./components/ChunkViewer";
import GraphView from "./components/GraphView";
import QAChat from "./components/QAChat";

export default function App() {
  const [status, setStatus] = useState(null);
  const [results, setResults] = useState([]);
  const [selectedChunk, setSelectedChunk] = useState(null);
  const [graphData, setGraphData] = useState({ nodes: [], edges: [] });

  useEffect(() => {
    fetchStatus().then(setStatus).catch(() => setStatus({ ok: false }));
  }, []);

  async function onSearch(query, topK) {
    const data = await searchSemantic(query, topK);
    const hits = data.results || [];
    setResults(hits);
    if (hits.length > 0) {
      setSelectedChunk(hits[0].chunk);
      const nodeId = `node:file:${hits[0].chunk.file_path}`;
      const subgraph = await loadSubgraph(nodeId, 2).catch(() => ({ nodes: [], edges: [] }));
      setGraphData(subgraph);
    }
  }

  return (
    <div className="app">
      <header className="hero">
        <h1>Personal Knowledge Graph Builder</h1>
        <p>Local semantic retrieval and graph exploration for your projects.</p>
      </header>

      <section className="status-bar">
        <span>API: {status?.ok ? "online" : "offline"}</span>
        <span>Vector: {status?.vector_store || "n/a"}</span>
        <span>Model: {status?.embedding_model || "n/a"}</span>
      </section>

      <main className="layout">
        <div className="panel left">
          <SearchPanel onSearch={onSearch} results={results} onSelectChunk={setSelectedChunk} />
        </div>

        <div className="panel center">
          <GraphView graph={graphData} />
        </div>

        <div className="panel right">
          <ChunkViewer chunk={selectedChunk} />
          <QAChat />
        </div>
      </main>
    </div>
  );
}
