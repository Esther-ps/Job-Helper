from pathlib import Path

from job_helper.application.cv_photo_validation import (
    is_valid_cv_photo_file,
    resolve_valid_cv_photo_path,
)

_PNG_HEADER = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8


def test_rejects_corrupt_photo_file(tmp_path: Path) -> None:
    path = tmp_path / "cv-photo.jpg"
    path.write_bytes(b"not an image")
    assert not is_valid_cv_photo_file(path)
    assert resolve_valid_cv_photo_path(tmp_path) is None


def test_accepts_minimal_png(tmp_path: Path) -> None:
    path = tmp_path / "cv-photo.png"
    path.write_bytes(_PNG_HEADER)
    assert is_valid_cv_photo_file(path)
    assert resolve_valid_cv_photo_path(tmp_path) == path
