from pathlib import Path

from pkg.core.chunker import chunk_text


def test_chunker_overlap() -> None:
    text = " ".join([f"Sentence {i}." for i in range(60)])
    chunks = chunk_text(
        text=text,
        file_path=Path("demo.md"),
        source_type="markdown",
        language="markdown",
        target_tokens=30,
        overlap_tokens=10,
        mtime=123,
    )

    assert len(chunks) >= 2
    assert chunks[0].chunk_id != chunks[1].chunk_id
    assert chunks[0].end_line >= chunks[0].start_line
