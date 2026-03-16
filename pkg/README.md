# PKGB - Personal Knowledge Graph Builder

PKGB is a local-first CLI and API system that scans repositories, documentation, notebooks, PDFs, and CLI history; extracts entities/relations; stores vector embeddings and a graph; and supports semantic retrieval and RAG-style answers with provenance.

## Features

- CLI with Typer:
  - `init`, `scan`, `index`, `graph-build`, `query`, `visualize`, `export`, `status`, `update`, `prune-cache`
- Extractors:
  - markdown, python/js/ts code, notebooks, pdf, cli history
- Chunking with overlap and provenance metadata
- Embeddings via `sentence-transformers` (`all-MiniLM-L6-v2`)
- Vector stores:
  - FAISS default
  - Chroma adapter
- Graph engine:
  - NetworkX core
  - Neo4j export support (CSV)
- FastAPI backend endpoints for search/query/graph/status
- React + Vite + D3 frontend visualization
- SQLite manifest cache for incremental indexing

## Directory Structure

```
pkg/
  pyproject.toml
  README.md
  .pkgignore
  .pkg_config.yaml
  src/pkg/
    __main__.py
    cli/
    core/
    api/
    web/
frontend/
tests/
docs/
```

## Installation

1. Create and activate a virtual environment.

```powershell
cd pkg
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Optional frontend setup.

```powershell
cd ..\frontend
npm install
```

## Linux Installation

PKGB works on Linux. Full guide: `../docs/linux-installation.md`.

Quick start on Linux:

```bash
cd pkg
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
python -m pkg init
python -m pkg scan ../projects
python -m pkg index ../projects
python -m pkg graph-build
python -m pkg query "How do I run tests?"
```

Start API and frontend on Linux:

```bash
# terminal 1
cd pkg
uvicorn pkg.api.server:app --reload --port 8080
```

```bash
# terminal 2
cd frontend
npm install
npm run dev
```

## CLI Usage

From `pkg/` directory:

```powershell
python -m pkg init
python -m pkg scan ..\
python -m pkg index ..\
python -m pkg graph-build
python -m pkg query "How do I run tests?"
```

Equivalent installed script:

```powershell
pkg init
pkg scan ..\
pkg index ..\
pkg graph-build
pkg query "How do I run tests?"
```

## API Server

From `pkg/` directory:

```powershell
uvicorn pkg.api.server:app --reload --port 8080
```

Endpoints:

- `GET /status`
- `GET /metrics`
- `POST /search`
- `POST /query`
- `GET /graph/node/{node_id}`
- `GET /graph/subgraph?node={node_id}&depth=2`
- `POST /admin/reindex`

## Frontend

Development server:

```powershell
cd frontend
npm run dev
```

Production build:

```powershell
cd frontend
npm run build
```

FastAPI serves static frontend automatically when `frontend/dist` exists.

## Example Workflow

```powershell
cd pkg
python -m pkg init
python -m pkg scan ..\projects
python -m pkg index ..\projects
python -m pkg graph-build
python -m pkg query "How do I run tests?"
```

## Testing

From `pkg/` directory:

```powershell
pytest ..\tests -q
```

## Notes

- Cache data is stored in `.pkg_cache/`
- Configuration is centralized in `.pkg_config.yaml`
- Incremental indexing is based on `manifest.sqlite` file hash + mtime tracking
- Local-first behavior is default; no external APIs are required for baseline operation
