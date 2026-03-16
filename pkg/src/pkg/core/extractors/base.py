"""Base extractor contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from pkg.core.models import ExtractResult


class BaseExtractor(ABC):
    """Unified interface all extractors must implement."""

    @abstractmethod
    def can_handle(self, path: Path) -> bool:
        """Return True if this extractor can process the path."""

    @abstractmethod
    def extract(self, file_path: Path) -> ExtractResult:
        """Extract raw text and structural candidates from file."""
