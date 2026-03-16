from pathlib import Path

from pkg.core.extractors.md_extractor import MarkdownExtractor


def test_md_extractor_headings_and_links(tmp_path: Path) -> None:
    content = """# Title\n\nSome text with [link](https://example.com).\n\n## Setup\nRun this code.\n"""
    path = tmp_path / "README.md"
    path.write_text(content, encoding="utf-8")

    extractor = MarkdownExtractor()
    result = extractor.extract(path)

    heading_nodes = [node for node in result.candidate_nodes if node.node_type == "heading"]
    assert len(heading_nodes) == 2

    mention_edges = [edge for edge in result.candidate_edges if edge.edge_type == "mentions"]
    assert mention_edges
