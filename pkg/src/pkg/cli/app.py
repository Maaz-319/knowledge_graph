"""Typer CLI app for PKGB."""

from __future__ import annotations

import time
from pathlib import Path

import typer
from rich import print

from pkg.core.config import load_config, write_default_config
from pkg.core.logging_utils import configure_logging
from pkg.core.pipeline import PipelineContext, build_graph, index_files, query, scan_files


app = typer.Typer(help="Personal Knowledge Graph Builder CLI")


def _load_context(project_root: Path) -> PipelineContext:
    config = load_config(project_root)
    configure_logging(project_root / config.cache_dir, level=config.log_level)
    return PipelineContext(project_root=project_root, config=config)


@app.command("init")
def init(project_root: Path = typer.Option(Path("."), help="Project root path.")) -> None:
    """Initialize config, cache directory, and default ignore file."""
    project_root = project_root.resolve()
    config_path = write_default_config(project_root)
    cache_dir = project_root / ".pkg_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    ignore_path = project_root / ".pkgignore"
    if not ignore_path.exists():
        ignore_path.write_text(
            ".git/\nnode_modules/\nvenv/\n.venv/\n__pycache__/\ndist/\nbuild/\n*.log\n",
            encoding="utf-8",
        )

    ctx = _load_context(project_root)
    ctx.close()
    print(f"[green]Initialized PKGB at {project_root}[/green]")
    print(f"Config: {config_path}")


@app.command("scan")
def scan(
    path: list[Path] = typer.Argument(..., help="Paths to scan."),
    dry_run: bool = typer.Option(True, help="Dry-run discovery only."),
) -> None:
    """Scan source paths and print candidate files."""
    project_root = Path(".").resolve()
    context = _load_context(project_root)
    try:
        candidates = scan_files(project_root, context.config, [p.resolve() for p in path])
        print(f"[cyan]Discovered {len(candidates)} candidate files[/cyan]")
        for file_path in candidates[:200]:
            print(file_path.as_posix())
        if dry_run:
            print("Dry-run mode complete.")
    finally:
        context.close()


@app.command("index")
def index(
    path: list[Path] = typer.Argument(..., help="Paths to index."),
    force: bool = typer.Option(False, help="Force reindexing unchanged files."),
    dry_run: bool = typer.Option(False, help="Plan indexing without writes."),
) -> None:
    """Index discovered files into vector and graph stores."""
    project_root = Path(".").resolve()
    context = _load_context(project_root)
    try:
        candidates = scan_files(project_root, context.config, [p.resolve() for p in path])
        stats = index_files(context, candidates, force=force, dry_run=dry_run)
        print(f"[green]Index complete[/green] {stats}")
    finally:
        context.close()


@app.command("graph-build")
def graph_build() -> None:
    """Build graph statistics from current in-memory graph state."""
    project_root = Path(".").resolve()
    context = _load_context(project_root)
    try:
        stats = build_graph(context)
        print(f"[green]Graph ready[/green] {stats}")
    finally:
        context.close()


@app.command("query")
def query_cmd(
    question: str = typer.Argument(..., help="Natural language question."),
    top_k: int = typer.Option(8, help="Top-k retrieval count."),
    use_graph: bool = typer.Option(True, help="Use graph expansion."),
) -> None:
    """Run hybrid semantic + graph query and print answer."""
    project_root = Path(".").resolve()
    context = _load_context(project_root)
    try:
        response = query(context, question=question, top_k=top_k, use_graph=use_graph)
        print("[bold]Answer[/bold]")
        print(response["answer"])
    finally:
        context.close()


@app.command("visualize")
def visualize(port: int = typer.Option(8080, help="API/UI server port.")) -> None:
    """Start FastAPI server for visualization and API access."""
    import uvicorn

    uvicorn.run("pkg.api.server:app", host="127.0.0.1", port=port, reload=True)


@app.command("export")
def export(
    fmt: str = typer.Argument("graphml", help="Export format: graphml|neo4j-cypher"),
    out_dir: Path = typer.Option(Path("exports"), help="Output directory."),
) -> None:
    """Export graph artifacts in requested format."""
    project_root = Path(".").resolve()
    context = _load_context(project_root)
    try:
        out_dir = out_dir.resolve()
        if fmt == "graphml":
            target = out_dir / "graph.graphml"
            context.graph_builder.export_graphml(target)
            print(f"Exported graphml: {target}")
        elif fmt in {"neo4j-cypher", "neo4j"}:
            nodes_path, edges_path = context.graph_builder.export_to_neo4j(out_dir)
            print(f"Exported neo4j CSVs: {nodes_path}, {edges_path}")
        else:
            raise typer.BadParameter("Unsupported format")
    finally:
        context.close()


@app.command("status")
def status() -> None:
    """Print cache and graph status summary."""
    project_root = Path(".").resolve()
    context = _load_context(project_root)
    try:
        stats = context.graph_builder.graph_stats()
        print({
            "cache_dir": (project_root / context.config.cache_dir).as_posix(),
            "manifest": (project_root / context.config.manifest_path).as_posix(),
            "graph": stats,
            "timestamp": int(time.time()),
        })
    finally:
        context.close()


@app.command("prune-cache")
def prune_cache(days: int = typer.Option(30, help="Delete tombstones older than days.")) -> None:
    """Prune tombstone records from manifest cache."""
    project_root = Path(".").resolve()
    context = _load_context(project_root)
    try:
        cutoff = int(time.time()) - days * 86400
        count = context.manifest.prune_tombstones(cutoff)
        print(f"Pruned tombstones: {count}")
    finally:
        context.close()


@app.command("update")
def update(path: list[Path] = typer.Argument(..., help="Paths to update index from.")) -> None:
    """Incremental update wrapper around index command."""
    project_root = Path(".").resolve()
    context = _load_context(project_root)
    try:
        candidates = scan_files(project_root, context.config, [p.resolve() for p in path])
        stats = index_files(context, candidates, force=False, dry_run=False)
        print(f"Update complete: {stats}")
    finally:
        context.close()
