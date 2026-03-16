"""Configuration loading and defaults for PKGB."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

import yaml


DEFAULT_CONFIG_NAME = ".pkg_config.yaml"
DEFAULT_IGNORE_NAME = ".pkgignore"


@dataclass(slots=True)
class PkgConfig:
    """Centralized project configuration."""

    project_root: str = "."
    includes: list[str] = field(
        default_factory=lambda: [
            "**/*",
            "**/LICENSE",
            "**/.bash_history",
            "**/.zsh_history",
            "**/.pwsh_history",
        ]
    )
    excludes: list[str] = field(default_factory=lambda: [".git/", "node_modules/", "venv/", ".venv/"])
    max_file_size_mb: int = 5
    chunk_target_tokens: int = 300
    chunk_overlap_tokens: int = 60
    embedding_model: str = "all-MiniLM-L6-v2"
    vector_store: str = "faiss"
    graph_engine: str = "networkx"
    faiss_index_path: str = ".pkg_cache/faiss.index"
    manifest_path: str = ".pkg_cache/manifest.sqlite"
    cache_dir: str = ".pkg_cache"
    ignore_file: str = ".pkgignore"
    parallel_workers: int = 4
    include_hidden: bool = False
    follow_symlinks: bool = False
    log_level: str = "INFO"

    @property
    def cache_path(self) -> Path:
        """Path object to cache directory."""
        return Path(self.cache_dir)


def load_config(project_root: Path, config_path: Path | None = None) -> PkgConfig:
    """Load config from yaml and overlay onto defaults."""
    cfg_path = config_path or project_root / DEFAULT_CONFIG_NAME
    if not cfg_path.exists():
        return PkgConfig(project_root=str(project_root))

    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    base = PkgConfig(project_root=str(project_root))
    # merged: dict[str, Any] = base.__dict__.copy()
    merged: dict[str, Any] = asdict(base)
    merged.update(raw)
    return PkgConfig(**merged)


def write_default_config(project_root: Path) -> Path:
    """Write default config file and return path."""
    path = project_root / DEFAULT_CONFIG_NAME
    if path.exists():
        return path

    # data = PkgConfig(project_root=str(project_root)).__dict__
    data = asdict(PkgConfig(project_root=str(project_root)))
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path
