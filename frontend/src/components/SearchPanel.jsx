import { useState } from "react";

export default function SearchPanel({ onSearch, results, onSelectChunk }) {
  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState(8);

  async function submit(event) {
    event.preventDefault();
    if (!query.trim()) return;
    await onSearch(query, topK);
  }

  return (
    <div>
      <h2>Semantic Search</h2>
      <form onSubmit={submit} className="search-form">
        <textarea
          rows={3}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ask about your codebase and docs"
        />
        <div className="row">
          <label>
            Top K
            <input
              type="number"
              min={1}
              max={50}
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
            />
          </label>
          <button type="submit">Search</button>
        </div>
      </form>

      <ul className="results">
        {results.map((hit) => (
          <li key={hit.chunk.chunk_id} onClick={() => onSelectChunk(hit.chunk)}>
            <strong>{hit.chunk.file_path}</strong>
            <p>{hit.chunk.text.slice(0, 140)}...</p>
            <small>
              score: {hit.score.toFixed(4)} | lines: {hit.chunk.start_line}-{hit.chunk.end_line}
            </small>
          </li>
        ))}
      </ul>
    </div>
  );
}
