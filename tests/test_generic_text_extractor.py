from pathlib import Path

from pkg.core.extractors.generic_text_extractor import GenericTextExtractor


def test_generic_text_extractor_supported_extensions(tmp_path: Path) -> None:
    path = tmp_path / "sample.tsx"
    path.write_text(
        """
class Widget {}
function runBuild() {
  return true;
}
""",
        encoding="utf-8",
    )

    extractor = GenericTextExtractor()
    assert extractor.can_handle(path)

    result = extractor.extract(path)
    assert result.source_type == "generic_text"
    node_types = {node.node_type for node in result.candidate_nodes}
    assert "file" in node_types
    assert "class" in node_types
    assert "function" in node_types


def test_generic_text_extractor_license_file(tmp_path: Path) -> None:
    path = tmp_path / "LICENSE"
    path.write_text("Sample license text", encoding="utf-8")

    extractor = GenericTextExtractor()
    assert extractor.can_handle(path)
    result = extractor.extract(path)
    assert result.language == "text"
    assert result.text == "Sample license text"
