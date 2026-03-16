# PKGB Linux Installation and Run Guide

This guide covers local installation and execution on Linux (Ubuntu and similar distributions).

## Compatibility

PKGB is Linux-compatible.

- Language runtime: Python 3.10+
- Frontend runtime: Node.js 18+ and npm
- Default vector backend: FAISS via faiss-cpu

## 1. System Prerequisites

Install base tooling:

```bash
sudo apt update
sudo apt install -y \
  python3 python3-venv python3-pip \
  build-essential git curl
```

Install Node.js 18+ if needed:

```bash
# Option A: distro package (may be older)
sudo apt install -y nodejs npm

# Option B: NodeSource for recent LTS
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs
```

Verify versions:

```bash
python3 --version
node --version
npm --version
```

## 2. Python Environment Setup

From repository root:

```bash
cd pkg
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Optional editable install for the pkg command:

```bash
pip install -e .
```

## 3. Frontend Setup

From repository root:

```bash
cd frontend
npm install
```

## 4. Initialize PKGB

From repository root:

```bash
cd pkg
python -m pkg init
```

This creates:

- .pkg_config.yaml
- .pkgignore
- .pkg_cache/manifest.sqlite

## 5. Scan and Index

From pkg directory:

```bash
python -m pkg scan ../projects
python -m pkg index ../projects
python -m pkg graph-build
```

Example query:

```bash
python -m pkg query "How do I run tests?"
```

## 6. Start API Server

From pkg directory:

```bash
uvicorn pkg.api.server:app --reload --port 8080
```

from pkg
```bash
PYTHONPATH=src uvicorn pkg.api.server:app --reload --port 8080
```

API health:

```bash
curl http://127.0.0.1:8080/status
```

## 7. Start Frontend

In a separate terminal:

```bash
cd frontend
npm run dev
```

Open the URL shown by Vite, typically http://127.0.0.1:5173.

## 8. Run Tests

From pkg directory:

```bash
pytest ../tests -q
```

## 9. Production Build Flow

Build frontend:

```bash
cd frontend
npm run build
```

Then run API from pkg directory. If frontend build output exists at frontend/dist, FastAPI serves static files.

## 10. Troubleshooting

If faiss-cpu fails to install:

- Ensure Python version is 3.10+ and pip is up to date.
- Retry in a fresh virtual environment.

If sentence-transformers model download is blocked:

- Confirm internet access on first run.
- Keep the environment online for initial model cache warmup.

If npm install fails:

- Confirm Node.js major version is 18 or newer.
- Remove node_modules and retry:

```bash
cd frontend
rm -rf node_modules package-lock.json
npm install
```

If pytest is not found:

- Activate the virtual environment first:

```bash
cd pkg
source .venv/bin/activate
pytest ../tests -q
```

## 11. Linux Example Workflow

```bash
cd pkg
python -m pkg init
python -m pkg scan ../projects
python -m pkg index ../projects
python -m pkg graph-build
python -m pkg query "How do I run tests?"
```
