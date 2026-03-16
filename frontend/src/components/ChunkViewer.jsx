export default function ChunkViewer({ chunk }) {
  if (!chunk) {
    return (
      <div>
        <h2>Chunk Viewer</h2>
        <p>Select a search result to inspect provenance.</p>
      </div>
    );
  }

  return (
    <div>
      <h2>Chunk Viewer</h2>
      <p>
        <strong>{chunk.file_path}</strong> lines {chunk.start_line}-{chunk.end_line}
      </p>
      <pre className="chunk">{chunk.text}</pre>
    </div>
  );
}
