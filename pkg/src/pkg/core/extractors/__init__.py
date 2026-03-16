"""Extractor modules for supported source types."""

from pkg.core.extractors.base import BaseExtractor
from pkg.core.extractors.md_extractor import MarkdownExtractor
from pkg.core.extractors.code_extractor import CodeExtractor
from pkg.core.extractors.ipynb_extractor import NotebookExtractor
from pkg.core.extractors.pdf_extractor import PdfExtractor
from pkg.core.extractors.cli_history_extractor import CliHistoryExtractor
from pkg.core.extractors.generic_text_extractor import GenericTextExtractor


def build_extractors() -> list[BaseExtractor]:
    """Return extractor instances in priority order."""
    return [
        MarkdownExtractor(),
        CodeExtractor(),
        NotebookExtractor(),
        PdfExtractor(),
        CliHistoryExtractor(),
        GenericTextExtractor(),
    ]
