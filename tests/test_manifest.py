from pathlib import Path

from pkg.core.manifest import ManifestDB


def test_manifest_change_detection(tmp_path: Path) -> None:
    db = ManifestDB(tmp_path / "manifest.sqlite")
    file_path = tmp_path / "demo.txt"
    file_path.write_text("hello", encoding="utf-8")

    assert db.file_has_changed(file_path) is True
    db.register_file(file_path, indexed_at=1)
    assert db.file_has_changed(file_path) is False

    file_path.write_text("hello world", encoding="utf-8")
    assert db.file_has_changed(file_path) is True
    db.close()
