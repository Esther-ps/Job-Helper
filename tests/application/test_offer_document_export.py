from pathlib import Path

import pytest

from job_helper.application.cover_letter_errors import OfferExportOverwriteDeniedError
from job_helper.application.offer_document_export import (
    default_cover_letter_path,
    default_cv_markdown_path,
    default_cv_pdf_path,
    default_offer_dir,
    export_offer_markdown,
    migrate_flat_cover_letter_if_present,
    safe_offer_id,
)

_CONTENT = "Texto de documento.\n"


def test_safe_offer_id_strips_unsafe_characters() -> None:
    assert safe_offer_id("job/123?x=1") == "job123x1"


def test_default_paths_under_data_offers_id(tmp_path: Path) -> None:
    data_dir = tmp_path / "data" / "notebook-prueba"
    offer_id = "linkedin-99"
    assert default_offer_dir(data_dir, offer_id) == data_dir / "offers" / "linkedin-99"
    assert default_cover_letter_path(data_dir, offer_id) == (
        data_dir / "offers" / "linkedin-99" / "cover-letter.md"
    )
    assert default_cv_markdown_path(data_dir, offer_id) == (
        data_dir / "offers" / "linkedin-99" / "cv.md"
    )
    assert default_cv_pdf_path(data_dir, offer_id) == (
        data_dir / "offers" / "linkedin-99" / "cv.pdf"
    )


def test_refuses_overwrite_without_confirmation(tmp_path: Path) -> None:
    target = tmp_path / "offers" / "1" / "cv.md"
    target.parent.mkdir(parents=True)
    target.write_text("anterior", encoding="utf-8")
    with pytest.raises(OfferExportOverwriteDeniedError, match="sobrescritura"):
        export_offer_markdown(target, _CONTENT, allow_overwrite=False)


def test_migrate_legacy_cover_letter_latin1(tmp_path: Path) -> None:
    data_dir = tmp_path
    legacy = data_dir / "cover-letters" / "latin.md"
    legacy.parent.mkdir(parents=True)
    legacy.write_bytes("carta caf\xe9\n".encode("latin-1"))
    migrated = migrate_flat_cover_letter_if_present(data_dir, "latin")
    target = default_cover_letter_path(data_dir, "latin")
    assert migrated == target
    assert "caf" in target.read_text(encoding="utf-8")


def test_migrate_flat_cover_letter_copies_legacy_once(tmp_path: Path) -> None:
    data_dir = tmp_path
    legacy = data_dir / "cover-letters" / "111.md"
    legacy.parent.mkdir(parents=True)
    legacy.write_text("carta legacy", encoding="utf-8")
    migrated = migrate_flat_cover_letter_if_present(data_dir, "111")
    target = default_cover_letter_path(data_dir, "111")
    assert migrated == target
    assert target.is_file()
    assert "carta legacy" in target.read_text(encoding="utf-8")
    legacy.write_text("otro", encoding="utf-8")
    again = migrate_flat_cover_letter_if_present(data_dir, "111")
    assert again == target
    assert "carta legacy" in target.read_text(encoding="utf-8")
