"""Text normalization and overlap-aware chunking."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from pkg.core.models import Chunk


SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def normalize_text(text: str) -> str:
    """Normalize whitespace and remove control characters except newlines/tabs."""
    text = "".join(ch for ch in text if ch == "\n" or ch == "\t" or ch.isprintable())
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def estimate_tokens(text: str) -> int:
    """Simple token estimate for stable local operation without mandatory token libs."""
    # Approximation: 1 token ~= 4 chars for English text.
    return max(1, len(text) // 4)


def _split_sentences(text: str) -> list[str]:
    """Split text into sentence-like units."""
    parts = SENTENCE_RE.split(text)
    return [part.strip() for part in parts if part.strip()]


def _chunk_id(file_path: Path, start_line: int, end_line: int, mtime: int) -> str:
    """Generate stable chunk identifier from provenance anchors."""
    raw = f"{file_path.as_posix()}:{start_line}:{end_line}:{mtime}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def chunk_text(
    text: str,
    file_path: Path,
    source_type: str,
    language: str,
    target_tokens: int,
    overlap_tokens: int,
    mtime: int,
    line_start: int = 1,
    metadata: dict[str, str] | None = None,
) -> list[Chunk]:
    """Chunk text into overlapping windows and return typed Chunk objects."""
    cleaned = normalize_text(text)
    if not cleaned:
        return []

    sentences = _split_sentences(cleaned)
    chunks: list[Chunk] = []
    window: list[str] = []
    window_tokens = 0
    start_line = line_start

    for sentence in sentences:
        sentence_tokens = estimate_tokens(sentence)
        if window and window_tokens + sentence_tokens > target_tokens:
            chunk_text_value = " ".join(window).strip()
            lines = chunk_text_value.count("\n") + 1
            end_line = start_line + lines - 1
            cid = _chunk_id(file_path, start_line, end_line, mtime)
            chunks.append(
                Chunk(
                    chunk_id=cid,
                    text=chunk_text_value,
                    file_path=file_path.as_posix(),
                    start_line=start_line,
                    end_line=end_line,
                    source_type=source_type,
                    language=language,
                    metadata=metadata or {},
                )
            )

            # Keep overlap from tail of previous window.
            overlap_window: list[str] = []
            overlap_count = 0
            for tail_sentence in reversed(window):
                overlap_window.insert(0, tail_sentence)
                overlap_count += estimate_tokens(tail_sentence)
                if overlap_count >= overlap_tokens:
                    break
            window = overlap_window
            window_tokens = overlap_count
            start_line = max(line_start, end_line - (len(" ".join(window).splitlines()) - 1))

        window.append(sentence)
        window_tokens += sentence_tokens

    if window:
        chunk_text_value = " ".join(window).strip()
        lines = chunk_text_value.count("\n") + 1
        end_line = start_line + lines - 1
        cid = _chunk_id(file_path, start_line, end_line, mtime)
        chunks.append(
            Chunk(
                chunk_id=cid,
                text=chunk_text_value,
                file_path=file_path.as_posix(),
                start_line=start_line,
                end_line=end_line,
                source_type=source_type,
                language=language,
                metadata=metadata or {},
            )
        )

    return chunks
