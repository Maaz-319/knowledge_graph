"""SQLite manifest and cache index for incremental PKGB operations."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any

from pkg.core.models import Chunk, NodeDraft


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS files (
  file_path TEXT PRIMARY KEY,
  sha256 TEXT NOT NULL,
  mtime INTEGER NOT NULL,
  last_indexed_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS chunks (
  chunk_id TEXT PRIMARY KEY,
  file_path TEXT NOT NULL,
  start_line INTEGER NOT NULL,
  end_line INTEGER NOT NULL,
  embedding_id INTEGER,
  embedding_model TEXT,
  last_used INTEGER,
  text_fingerprint TEXT,
  FOREIGN KEY(file_path) REFERENCES files(file_path)
);

CREATE TABLE IF NOT EXISTS nodes (
  node_id TEXT PRIMARY KEY,
  node_type TEXT NOT NULL,
  file_path TEXT,
  properties TEXT
);

CREATE TABLE IF NOT EXISTS tombstones (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  file_path TEXT NOT NULL,
  deleted_at INTEGER NOT NULL
);
"""


class ManifestDB:
    """Manifest database wrapper with explicit transaction boundaries."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        """Create all required tables if not present."""
        self.conn.executescript(SCHEMA_SQL)
        self.conn.commit()

    @staticmethod
    def sha256_file(file_path: Path) -> str:
        """Compute sha256 hash for a file."""
        digest = hashlib.sha256()
        with file_path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def file_has_changed(self, file_path: Path) -> bool:
        """Check manifest record against current file mtime and hash."""
        mtime = int(file_path.stat().st_mtime)
        sha = self.sha256_file(file_path)
        row = self.conn.execute(
            "SELECT sha256, mtime FROM files WHERE file_path=?", (str(file_path),)
        ).fetchone()
        if row is None:
            return True
        return row["sha256"] != sha or row["mtime"] != mtime

    def register_file(self, file_path: Path, indexed_at: int) -> None:
        """Upsert file metadata after successful indexing."""
        mtime = int(file_path.stat().st_mtime)
        sha = self.sha256_file(file_path)
        self.conn.execute(
            """
            INSERT INTO files(file_path, sha256, mtime, last_indexed_at)
            VALUES(?, ?, ?, ?)
            ON CONFLICT(file_path) DO UPDATE SET
              sha256=excluded.sha256,
              mtime=excluded.mtime,
              last_indexed_at=excluded.last_indexed_at
            """,
            (str(file_path), sha, mtime, indexed_at),
        )
        self.conn.commit()

    def register_chunks(self, file_path: Path, chunks: list[Chunk]) -> None:
        """Replace chunk rows for one file after re-indexing."""
        self.conn.execute("DELETE FROM chunks WHERE file_path=?", (str(file_path),))
        for chunk in chunks:
            self.conn.execute(
                """
                INSERT INTO chunks(chunk_id, file_path, start_line, end_line, embedding_model, text_fingerprint)
                VALUES(?, ?, ?, ?, ?, ?)
                """,
                (
                    chunk.chunk_id,
                    str(file_path),
                    chunk.start_line,
                    chunk.end_line,
                    chunk.embedding_model,
                    hashlib.sha256(chunk.text.encode("utf-8", errors="ignore")).hexdigest(),
                ),
            )
        self.conn.commit()

    def register_nodes(self, nodes: list[NodeDraft]) -> None:
        """Upsert graph nodes into manifest table for traceability."""
        for node in nodes:
            self.conn.execute(
                """
                INSERT INTO nodes(node_id, node_type, file_path, properties)
                VALUES(?, ?, ?, ?)
                ON CONFLICT(node_id) DO UPDATE SET
                  node_type=excluded.node_type,
                  file_path=excluded.file_path,
                  properties=excluded.properties
                """,
                (
                    node.node_id,
                    node.node_type,
                    node.properties.get("file_path"),
                    str(node.properties),
                ),
            )
        self.conn.commit()

    def mark_deleted(self, file_path: Path, deleted_at: int) -> None:
        """Track deletion tombstones for delayed hard prune."""
        self.conn.execute(
            "INSERT INTO tombstones(file_path, deleted_at) VALUES(?, ?)",
            (str(file_path), deleted_at),
        )
        self.conn.execute("DELETE FROM files WHERE file_path=?", (str(file_path),))
        self.conn.execute("DELETE FROM chunks WHERE file_path=?", (str(file_path),))
        self.conn.commit()

    def prune_tombstones(self, older_than_epoch: int) -> int:
        """Delete tombstones older than threshold and return count."""
        cur = self.conn.execute(
            "DELETE FROM tombstones WHERE deleted_at < ?", (older_than_epoch,)
        )
        self.conn.commit()
        return cur.rowcount or 0

    def list_chunk_ids(self) -> list[str]:
        """Return all chunk ids known by manifest."""
        rows = self.conn.execute("SELECT chunk_id FROM chunks").fetchall()
        return [row["chunk_id"] for row in rows]

    def close(self) -> None:
        """Close SQLite connection."""
        self.conn.close()
