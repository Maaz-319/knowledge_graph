"""File discovery utilities with .pkgignore and size/binary filtering."""

from __future__ import annotations

import fnmatch
import mimetypes
from dataclasses import dataclass
from pathlib import Path


DEFAULT_EXCLUDES = {
    ".git/",
    "node_modules/",
    "venv/",
    ".venv/",
    "__pycache__/",
    "dist/",
    "build/",
}


@dataclass(slots=True)
class FileMeta:
    """Discovered file metadata used by indexing pipeline."""

    file_path: Path
    size_bytes: int
    mtime: int


def read_pkgignore(path: Path) -> list[str]:
    """Read ignore patterns from .pkgignore file."""
    if not path.exists():
        return []
    patterns: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        patterns.append(stripped)
    return patterns


def is_binary_file(path: Path) -> bool:
    """Detect binary files using MIME and content heuristics with no external deps."""
    mime, _ = mimetypes.guess_type(str(path))
    if mime is not None and mime.startswith("text"):
        return False

    # Heuristic: NUL bytes in the first chunk strongly suggest binary content.
    try:
        sample = path.open("rb").read(2048)
    except OSError:
        return True
    if b"\x00" in sample:
        return True

    return False


def _match_any(path_str: str, patterns: list[str]) -> bool:
    for pattern in patterns:
        normalized = pattern.replace("\\", "/")
        if fnmatch.fnmatch(path_str, normalized) or fnmatch.fnmatch(path_str + "/", normalized):
            return True
    return False


def discover_files(
    paths: list[Path],
    includes: list[str],
    excludes: list[str],
    max_size_mb: int,
    include_hidden: bool = False,
    follow_symlinks: bool = False,
) -> list[FileMeta]:
    """Walk source paths and return candidate files for extraction."""
    results: list[FileMeta] = []
    max_size_bytes = max_size_mb * 1024 * 1024
    exclude_patterns = list(DEFAULT_EXCLUDES | set(excludes))

    for base in paths:
        for path in base.rglob("*"):
            if path.is_symlink() and not follow_symlinks:
                continue
            if not path.is_file():
                continue
            rel = path.as_posix()
            if not include_hidden and any(part.startswith(".") for part in path.parts if part not in (".", "..")):
                if path.name not in {".bash_history", ".zsh_history", ".pwsh_history"}:
                    continue
            if _match_any(rel, exclude_patterns):
                continue
            if includes and not _match_any(rel, includes):
                continue
            size = path.stat().st_size
            if size > max_size_bytes:
                continue
            if is_binary_file(path):
                continue
            results.append(FileMeta(file_path=path, size_bytes=size, mtime=int(path.stat().st_mtime)))

    return results
