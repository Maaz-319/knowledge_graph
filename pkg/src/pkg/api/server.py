"""FastAPI server for PKGB search, graph, and QA endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from pkg.api.routes.admin import router as admin_router
from pkg.api.routes.graph import router as graph_router
from pkg.api.routes.search import router as search_router
from pkg.api.routes.status import router as status_router
from pkg.core.config import load_config
from pkg.core.logging_utils import configure_logging
from pkg.core.pipeline import PipelineContext


app = FastAPI(title="PKGB API", version="0.1.0")

project_root = Path(".").resolve()
config = load_config(project_root)
configure_logging(project_root / config.cache_dir, level=config.log_level)
context = PipelineContext(project_root=project_root, config=config)

app.state.context = context

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(status_router)
app.include_router(search_router)
app.include_router(graph_router)
app.include_router(admin_router)

static_dir = project_root / "frontend" / "dist"
if static_dir.exists():
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="frontend")


@app.on_event("shutdown")
def _shutdown() -> None:
    """Release persistent resources at server shutdown."""
    context.close()
