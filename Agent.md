# agent.md — Personal Knowledge Graph Builder (PKGB)

**Purpose:** fully-specified project blueprint for a local-first, free-tech Personal Knowledge Graph Builder (PKGB). Use this file as the authoritative spec for building the CLI agent, backend, frontend, extractors, vector & graph stores, cache/manifest, RAG/QA, visualization, and future agentic features.

---

## 1. Project summary (short)

PKGB scans user repositories, notes, docs, and CLI history, extracts structured entities (files, functions, classes, headings, commands, commits, topics) and relations (defined_in, calls, imports, references, edited_by, mentions), stores:

* a **vector index** for semantic retrieval, and
* a **property graph** for structural queries and visualization.

All data is provenance-aware (file path, line ranges, commit hash, timestamp). Default operation is local/offline; optional connectors allow using local vector DBs or self-hosted services.

---

## 2. Single-line tech summary (free tech only)

* Embeddings: `sentence-transformers/all-MiniLM-L6-v2` via `sentence-transformers` Python package.
* Vector store (local): FAISS (FAISS) or Chroma (Chroma) as options; optional self-hosted Qdrant for more features.
* Graph: prototype with NetworkX; persistent export/import support for Neo4j or RDF via `rdflib`.
* Backend API: FastAPI + `uvicorn`.
* Frontend: React (Vite) for interactive graph UI and D3 visualizations via D3.js.
* Quick UI alternative: Streamlit for fast prototypes.
* Orchestration / RAG helpers: LangChain (optional).
* CLI scaffolding: `Typer` (Python) + UNIX-friendly shell scripts.
* Parsers: `tree-sitter` (multi-language AST), `pdfminer.six`/`pypdf`, `tesseract` (OCR), `gitpython` (git metadata).
* Language: Python 3.10+. Node.js + npm for frontend build tooling.

> Note: above entities are highlighted at first occurrence. Later references to these tools are plain text.

---

## 3. Overall architecture (textual)

1. **CLI agent** (`pkg` binary) — user entrypoint: init, scan, index, graph-build, query, visualize, export, update, prune-cache.
2. **File discovery** — walker that applies include/exclude globs + `.pkgignore` and size limits.
3. **Extractors** — file-type adapters (markdown, code, notebooks, pdf, cli-history). Each extractor produces chunks + candidate graph nodes.
4. **Chunker + Normalizer** — chunk text for embedding; normalize whitespace, strip binary noise.
5. **Embedding + Vector Store** — batch embed chunks and persist vectors + metadata into FAISS/Chroma/Qdrant.
6. **Entity & Relation Extractor** — AST + heuristics + optional LLM-assisted triple extraction to create nodes & typed edges.
7. **Graph Store** — in-memory NetworkX for operations; optional Neo4j export for persistent property-graph queries.
8. **Manifest & Cache** — manifest.sqlite with per-file checksums, chunk ids, and embedding metadata; incremental update engine.
9. **API server & Frontend** — FastAPI serves endpoints (search, graph queries); React + D3 UI for visualization and exploration.
10. **RAG & QA** — hybrid retrieval combining vector results + graph facts, orchestrated by LangChain-style logic or custom orchestrator.

---

## 4. Repository layout (recommended)

```
pkg/
├─ pyproject.toml
├─ src/pkg/
│  ├─ __main__.py          # entrypoint -> Typer CLI
│  ├─ cli/                 # CLI commands
│  ├─ core/
│  │  ├─ discovery.py
│  │  ├─ extractors/
│  │  │  ├─ md_extractor.py
│  │  │  ├─ code_extractor.py
│  │  │  ├─ ipynb_extractor.py
│  │  │  ├─ pdf_extractor.py
│  │  │  ├─ cli_history_extractor.py
│  │  ├─ chunker.py
│  │  ├─ embedder.py
│  │  ├─ vector_store.py
│  │  ├─ graph_builder.py
│  │  ├─ manifest.py
│  │  ├─ provenance.py
│  ├─ api/
│  │  ├─ server.py
│  │  ├─ routes/
│  ├─ web/
│  │  └─ static/ (build artifacts from frontend)
├─ frontend/
│  ├─ package.json
│  ├─ src/
│  │  ├─ App.jsx
│  │  ├─ components/
│  │  │  ├─ GraphView.jsx
│  │  │  ├─ SearchPanel.jsx
│  │  │  └─ ChunkViewer.jsx
├─ docs/
├─ .pkgignore
└─ README.md
```

---

## 5. Module-by-module breakdown (file-level details, functions, data flow)

> For each module we specify responsibilities, API surface (functions/classes), important algorithms, and notes about performance/configuration.

### 5.1 CLI (`src/pkg/cli`)

* **Purpose:** user entrypoint; thin wrapper around core services.
* **Tech:** `Typer` (preferred) or `click` if you prefer.
* **Commands (functions):**

  * `init(project_root: Path, config: Optional[Path])`

    * Create `.pkg_config.yaml`, `.pkg_cache/manifest.sqlite`, default `.pkgignore`.
  * `scan(paths: List[Path], since: Optional[date], force: bool)`

    * Calls discovery.discover_files, returns candidate files list.
  * `index(paths, batch_size=64, embedder="all-MiniLM-L6-v2")`

    * Runs extractors -> chunker -> embedder -> vector_store.
  * `graph-build(force=False)`

    * Uses graph_builder to produce nodes & edges from extracted data.
  * `query(q, top_k=8, use_graph=True)`

    * Orchestrates hybrid retrieval & optionally calls LLM for answer.
  * `visualize(port=8080)`

    * Launches FastAPI + serves frontend build or starts Streamlit.
  * `export(format, out_dir)`

    * Export graph: graphml/neo4j-cypher/rdf.
  * `status` / `prune-cache` / `update`.

**Important CLI behavior**

* All commands log to `.pkg_cache/logs` and show progress bars.
* All heavy tasks run with concurrency limits (configurable).
* `--dry-run` supported for `scan` and `index`.

---

### 5.2 Discovery (`src/pkg/core/discovery.py`)

* **Functions:**

  * `discover_files(paths, includes, excludes, max_size_mb)` -> yields file metadata.
  * `read_pkgignore(path)` -> returns patterns.
* **Details:**

  * Use `pathlib` + `globmatch` with patterns from `.pkgignore`.
  * Skip binary files via `mimetypes` and magic header checks.
  * Default excludes: `.git/`, `node_modules/`, `venv/`, `__pycache__/`, `dist/`, large archives.
* **Edge cases:** follow symlinks optionally; skip hidden files unless `--include-hidden`.

---

### 5.3 Extractors (`src/pkg/core/extractors/*.py`)

* **Unified extractor interface:**

  ```py
  class BaseExtractor:
      def can_handle(path: Path) -> bool
      def extract(file_path: Path) -> ExtractResult
  ```
* **ExtractResult**: `{text: str, chunks_meta: List[ChunkMeta], candidate_nodes: List[NodeDraft]}`
* **Implementations:**

  * `md_extractor.py` — parse headings, code fences, inline links. Use `mistune` or Python `markdown` to produce structured AST.
  * `code_extractor.py` — language-detect by extension, pass to tree-sitter or language-specific parser. Produce function/class nodes with signatures and docstrings. Also extract inline comments.

    * For Python: use `ast` module to collect `FunctionDef`, `ClassDef`, decorators, and docstrings. Map start/end lineno.
    * For JS/TS: use tree-sitter or fallback regex for exports/imports.
  * `ipynb_extractor.py` — read JSON; separate code & markdown cells; each cell becomes a chunk with metadata `{cell_index, cell_type}`.
  * `pdf_extractor.py` — `pypdf` or `pdfminer.six` to extract text per page. Provide page numbers as `line_range` surrogate.
  * `cli_history_extractor.py` — normalize `.bash_history`, extract commands + timestamps if present; associate last known cwd if provided by user.
* **Outputs:** textual chunks, per-chunk metadata (file_path, start_line, end_line, heading, language).

---

### 5.4 Chunker & Normalizer (`src/pkg/core/chunker.py`)

* **Purpose:** split extracted text into semantically coherent chunks for embeddings and evidence linking.
* **Configurable params:**

  * `target_tokens=300`, `overlap_tokens=60`, tokeniser = `tiktoken`-style or fallback `split by sentences` using `nltk`/`spacy`.
* **Algorithm:**

  1. Normalize whitespace and remove non-printables.
  2. Use sentence tokenizer to split into sentences.
  3. Accumulate sentences until token estimate ≥ target_tokens; emit chunk with overlap.
  4. Attach `chunk_id=sha256(file_path + start_line + end_line + mtime)`.
* **Outputs:** list of `Chunk` objects ready for embedding.

---

### 5.5 Embedder (`src/pkg/core/embedder.py`)

* **Purpose:** batch-embed chunks via sentence-transformers.
* **Tech:** `sentence-transformers` (local, CPU / optional GPU).
* **API:**

  * `Embedder(model_name="all-MiniLM-L6-v2", device="cpu")`
  * `embed_texts(list[str], batch_size=64) -> np.ndarray`
* **Implementation details:**

  * Use model from `sentence-transformers` with `.encode()` batched and `convert_to_numpy=True`.
  * Persist model name & version in chunk metadata.
* **Performance tips:**

  * Use GPU if available; otherwise tune `batch_size` to available RAM.
  * Cache embeddings keyed by `chunk_id` to avoid recomputation.

---

### 5.6 Vector store (`src/pkg/core/vector_store.py`)

* **Purpose:** persist embeddings + metadata; support similarity search.
* **Options implemented:** FAISS (default) and Chroma (fallback). Provide adapters with same API:

  * `upsert(chunks: List[Chunk], embeddings: np.ndarray)`
  * `search(query_embedding, top_k=10) -> List[RetrievalResult]`
  * `persist()` / `load()`
* **FAISS specifics:**

  * Use `faiss.IndexFlatIP` with normalized vectors (cosine sim via inner product).
  * Persist index with `faiss.write_index` and a separate metadata sqlite/json mapping `vector_id -> chunk_id`.
* **Chroma specifics:**

  * Use `chromadb` in local persistent mode, store metadata alongside.
* **Qdrant (optional):**

  * Provide a separate adapter that interacts with a local docker container for users wanting HTTP API and more features.

---

### 5.7 Graph builder (`src/pkg/core/graph_builder.py`)

* **Purpose:** convert extractor outputs + evidence into a graph of nodes and typed edges.
* **Graph model (node types):** file, heading, function, class, module, topic, command, commit, person.
* **Edge types:** defined_in, calls, imports, mentions, edited_by, references, subtopic_of.
* **Pipeline:**

  1. Intake `candidate_nodes` from extractors; normalize IDs (`node:<type>:<path>:<name>`).
  2. Add `defined_in` edges for functions -> file headings.
  3. Use static analysis from `code_extractor` to find `imports` and `calls` (simple name match + AST call graph heuristics).
  4. Use named entity detection (spaCy) to add `mentions` edges from docs -> topics.
  5. Optionally run LLM-assisted triple extraction on ambiguous chunks to add semantic relations (store `confidence`).
* **Storage:**

  * Use NetworkX `DiGraph` for prototyping and querying.
  * Provide `export_to_neo4j()` that writes CSVs or a cypher import script.
* **API:**

  * `build_graph(candidate_nodes, candidate_edges) -> Graph`
  * `query_graph_cypher(cypher)` (if Neo4j connected)
  * `graph_stats()` returns node/edge counts per type.

---

### 5.8 Manifest & cache (`src/pkg/core/manifest.py`)

* **Purpose:** incremental update; map processed files -> chunks -> embeddings -> node ids.
* **Storage:** `sqlite3` (manifest.sqlite) in `.pkg_cache/`.
* **Schema (SQL simplified):**

  ```sql
  CREATE TABLE files (
      file_path TEXT PRIMARY KEY,
      sha256 TEXT,
      mtime INTEGER,
      last_indexed_at INTEGER
  );
  CREATE TABLE chunks (
      chunk_id TEXT PRIMARY KEY,
      file_path TEXT,
      start_line INTEGER,
      end_line INTEGER,
      embedding_id INTEGER,
      embedding_model TEXT,
      last_used INTEGER
  );
  CREATE TABLE nodes (
      node_id TEXT PRIMARY KEY,
      node_type TEXT,
      file_path TEXT,
      properties JSON
  );
  ```
* **Functions:**

  * `file_has_changed(file_path)` -> compare sha256/mtime.
  * `register_chunks(file_path, chunks)`.
  * `prune_tombstones()` to remove deleted files' chunks/nodes.
* **Behavior:**

  * On `index`, skip files whose sha256 matches manifest (unless `--force`).
  * Keep LRU of chunk usage (for pruning).

---

### 5.9 Provenance (`src/pkg/core/provenance.py`)

* **Store for each data item:** `source_type`, `file_path`, `line_range`, `commit_hash`, `author`, `timestamp`, `tool_version`.
* **APIs:** `attach_provenance(node_or_edge, evidence_chunks)`.
* **Use:** always include provenance in query results so responses can show the user where each fact came from.

---

### 5.10 API server (`src/pkg/api/server.py`)

* **Framework:** FastAPI + Uvicorn.
* **Endpoints:**

  * `GET /status` — index & graph stats.
  * `POST /search` — semantic search; body: `{query, top_k}` -> returns list of chunks with metadata.
  * `POST /query` — RAG QA endpoint; body includes `query`, `top_k`, `use_graph`.
  * `GET /graph/node/{node_id}` — returns node details + neighbors.
  * `GET /graph/subgraph?node=node_id&depth=2` — returns JSON graph for rendering.
  * `POST /admin/reindex` — admin only; triggers background reindex (access controlled locally).
* **Implementation notes:**

  * Use asyncio for concurrent search + graph lookups.
  * Add CORS for frontend. Serve static files if frontend build is available.

---

### 5.11 Frontend (React + Vite) — `frontend/`

* **Purpose:** interactive exploration UI: search box, chunk viewer, graph explorer with D3, and simple QA chat window.
* **Build stack:** Vite + React + plain CSS or Tailwind (free).
* **Pages / Components:**

  * `SearchPanel.jsx` — input, displays top-K chunks with file + lines + "open file" action.
  * `ChunkViewer.jsx` — shows highlighted text & provenance; link to file in editor (via `vscode://` protocol optional).
  * `GraphView.jsx` — D3 force-directed graph; on node click show details & neighbors; supports filtering by node type and language.
  * `QAChat.jsx` — takes user query, calls `/query` endpoint, shows answer + evidence cards (chunk snippets).
* **Data flow:**

  * Fetch from FastAPI endpoints.
  * Use WebSocket for live progress when running `scan` or `index`.
* **How to create (exact steps):**

  1. `npm init vite@latest frontend --template react`
  2. `cd frontend && npm install`
  3. Implement components under `src/components/`. Use `d3-force` and `d3-selection` packages.
  4. Build with `npm run build` and place output in `pkg/web/static` or serve separately with its own dev server during development.
* **Alternative quick UI:** Streamlit app in `src/pkg/web/streamlit_ui.py` for rapid prototyping (fewer UI lines).

---

## 6. QA / RAG orchestration

* **Flow:**

  1. Embed user query using same embedder.
  2. Retrieve top-K chunks from vector store.
  3. Expand retrieval using graph: find node ids mentioned in retrieved chunks, fetch neighbors to provide structured facts.
  4. Compose assistant prompt template:

     ```
     Context (chunks):
     [CHUNK 1 with provenance]
     ...
     Graph facts:
     - <nodeA> <relation> <nodeB> (evidence: chunk_id)
     ...
     User question: {question}
     Task: Answer concisely, cite evidence chunks inline as [file_path:start-end].
     ```
  5. Call LLM (local or API) to generate final answer.
* **LLM options (free):**

  * Local LLM via `llama.cpp` or `.ggml` runtimes if user has hardware & model weights. (Note: model license & download outside scope.)
  * Use small open checkpoint locally or prefer structured summary + minimal LLM use. Provide adapter pattern so user can plug OpenAI if they choose later.
* **Prompt engineering:** store templates in `src/pkg/core/prompts/`. Log prompts used with result for audit.

---

## 7. Incremental updates & pruning details

* **Detecting changes:** compare file sha256 or git commit id; for git repos prefer commit-based mapping:

  * Use `git rev-parse --show-toplevel` to detect repo root.
  * For each file use `git log -n 1 --pretty=format:%H -- <file>` to get last commit hash.
* **What to re-index:**

  * If file sha256 changed -> re-extract & re-chunk -> re-embed changed chunks -> update vector store & graph edges related to removed/changed nodes.
* **Deletion handling:** when file removed, tombstone nodes and remove vector metadata; keep tombstones for 30 days before hard delete (configurable).
* **Cache pruning:** LRU by `last_used` from query logs; default keep last 100k chunks or 5GB whichever first.

---

## 8. Config file & .pkgignore (exact examples)

`.pkg_config.yaml`

```yaml
project_root: .
includes:
  - "**/*.md"
  - "**/*.py"
  - "**/*.ipynb"
  - "**/README*"
excludes:
  - ".git/"
  - "node_modules/"
  - "venv/"
max_file_size_mb: 5
chunk_target_tokens: 300
chunk_overlap_tokens: 60
embedding_model: "all-MiniLM-L6-v2"
vector_store: "faiss"  # options: faiss | chroma | qdrant
graph_engine: "networkx" # networkx | neo4j | rdflib
```

`.pkgignore` (example)

```
.git/
node_modules/
venv/
__pycache__/
dist/
build/
*.log
*.exe
*.dll
*.so
*.jpg
*.png
.DS_Store
```

---

## 9. Data schemas (concrete examples)

**Chunk JSON example**

```json
{
  "chunk_id":"sha256:/path/to/README.md:1:45:mtime",
  "text":"...chunk text...",
  "file_path":"/path/to/README.md",
  "start_line":1,
  "end_line":45,
  "source_type":"markdown",
  "language":"markdown",
  "metadata":{"heading":"Installation"},
  "embedding_model":"all-MiniLM-L6-v2",
  "created_at":"2025-03-13T10:00:00Z"
}
```

**Node JSON example**

```json
{
  "node_id":"node:function:/path/to/train.py:train_model",
  "type":"function",
  "label":"train_model",
  "properties":{
    "signature":"def train_model(cfg)",
    "file_path":"/path/to/train.py",
    "lines":[120,168],
    "language":"python",
    "docstring":"Trains..."
  },
  "evidence_chunks":["chunkid1","chunkid2"]
}
```

**Edge JSON example**

```json
{
 "edge_id":"edge:calls:nodeA->nodeB",
 "type":"calls",
 "from":"node:function:/path/A:foo",
 "to":"node:function:/path/B:bar",
 "properties":{"weight":0.87,"evidence_chunks":["chunkid14"]}
}
```

---

## 10. Tests & CI

* **Unit tests:** `pytest` for extractors, chunker, embedder adapters, manifest behavior.

  * Testcases: small repo with Python/MD files, ipynb example, a small PDF.
* **Integration tests:** end-to-end test that `scan -> index -> graph-build -> query` returns known expected evidence for a test query.
* **Performance tests:** benchmark embedding throughput (items/sec) and vector search latency on sample sizes (1k, 10k chunks).
* **Recommended CI:** GitHub Actions (workflow example in `docs/ci.yml`) to run tests on PRs. Use caching for pip/pipenv.

---

## 11. Run & dev instructions (commands)

### Local dev (backend & CLI)

1. Create venv:

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

   `requirements.txt` should include:

   ```
   typer[all]
   sentence-transformers
   faiss-cpu
   chromadb
   networkx
   fastapi
   uvicorn
   gitpython
   pypdf
   pdfminer.six
   python-magic
   tree_sitter
   spacy
   tiktoken
   ```
2. Initialize project:

   ```bash
   pkg init
   ```
3. Scan & index:

   ```bash
   pkg scan ./projects
   pkg index
   ```
4. Start API server:

   ```bash
   uvicorn pkg.api.server:app --reload --port 8080
   ```
5. Frontend dev:

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

### Quick run with Streamlit (prototype)

```bash
python -m streamlit run src/pkg/web/streamlit_ui.py
```

---

## 12. Security, privacy & export controls

* **Default:** never send data to external services unless user explicitly configures an API key (e.g., for cloud LLMs).
* **Redaction:** before `index`, provide `--interactive` mode to redact files or exclude paths containing secrets.
* **Encryption:** export graphs lever support for password-encrypted zip or GPG sign.
* **Access control:** if serving API beyond localhost, enable token-based auth or disable admin endpoints.

---

## 13. Logging & observability

* Structured JSON logs to `.pkg_cache/logs/` with level, module, message, timestamp.
* Add a `/metrics` endpoint exporting basic stats (nodes_count, edges_count, vectors_count) for Prometheus scraping (optional).

---

## 14. Deployment & portability

* **Local-first:** designed to run on laptop. For larger datasets or team use, you can promote vector store to Chroma/Qdrant running in Docker and graph to Neo4j.
* **Docker:** provide `Dockerfile` to run API + vector store adapters; `docker-compose.yml` for Qdrant/Neo4j optional stack.
* **Portability:** export/import mechanisms (GraphML, RDF/Turtle, FAISS index + metadata) allow moving data between instances.

---

## 15. Performance tuning & heuristics

* Embedding batch size: choose `batch_size=64` on CPU, larger on GPU.
* Chunk size tradeoff: 200–400 tokens recommended. Overlap 15–25% of tokens.
* FAISS index choose `IndexFlatIP` for simplicity; switch to `IVF` indices for >100k vectors (advanced tuning).

---

## 16. Future / extensible features (roadmap)

* LLM-assisted relation extraction (Tier-2) using local LLMs.
* Dynamic code callgraph via running test harness to capture runtime traces.
* VSCode extension to query PKGB from within editor.
* Multi-user sync with identity & access controls for team KB.
* Agentic workflows: automated refactoring suggestions using graph constraints + LLM code generation.

---

## 17. Example prompt templates (store in `src/pkg/core/prompts/`)

**Triple extraction (for LLM-assisted mode):**

```
Extract entities and relations from the following snippet. Output as JSON array of triples:
[
  {"subject":"<text>", "subject_type":"function|class|file|topic", "predicate":"calls|defines|mentions|depends_on", "object":"<text>", "evidence":"<line_range>", "confidence":0.0}
]
Snippet:
---
{chunk_text}
---
```

**RAG QA composition:**

```
Use the context and graph facts below to answer the user's question. Cite any statements with evidence using [file_path:start-end].

Context chunks:
{chunk_1}
...

Graph facts:
- {nodeA} {relation} {nodeB} (evidence: {chunk_id})

Question:
{user_question}

Answer (concise):
```

---

## 18. Tests you should create now (minimal)

* `tests/test_md_extractor.py` — md -> headings & code blocks extraction.
* `tests/test_chunker.py` — tokenization & overlaps correctness.
* `tests/test_embedder.py` — embedding shape & caching behavior.
* `tests/test_vector_store.py` — upsert + search returns original chunk for exact query.
* `tests/test_manifest.py` — file change detection.

---

## 19. Additional small but important details (gotchas & behavior)

* **Binary files**: skip by default; allow explicit flag `--ocr` to OCR images/pdfs.
* **Large PDFs**: extract per page; allow `--pages 1-5` limit.
* **Notebook outputs**: skip heavy binary outputs; keep cell outputs short.
* **CLI history**: normalise long commands (>4096 chars) and consider truncating arguments for privacy.
* **Duplicate detection**: compute chunk text fingerprint and dedupe identical chunks across files (useful for READMEs reused across repos).
* **Time zones**: store timestamps in UTC (ISO8601).

---

## 20. Deliverables & checklist (what you’ll implement in order)

1. Repo skeleton + CLI scaffolding (`Typer`) + `pkg init`.
2. Discovery & `.pkgignore` support.
3. Markdown & Python extractors + chunker.
4. Embedder + FAISS adapter + manifest caching.
5. `pkg index` end-to-end pipeline for small repo.
6. NetworkX graph builder + `pkg graph-build`.
7. FastAPI server endpoints for search & graph.
8. React frontend with D3 graph viewer + QA chat.
9. Tests & CI.
10. Optional: Chroma/Qdrant adapter; Neo4j export; LLM-assisted extraction.

---

## 21. Estimated config defaults (copy into config)

```yaml
max_file_size_mb: 5
chunk_target_tokens: 300
chunk_overlap_tokens: 60
embedding_model: "all-MiniLM-L6-v2"
vector_store: "faiss"
faiss_index_path: ".pkg_cache/faiss.index"
manifest_path: ".pkg_cache/manifest.sqlite"
cache_dir: ".pkg_cache/"
ignore_file: ".pkgignore"
parallel_workers: 4
```

---