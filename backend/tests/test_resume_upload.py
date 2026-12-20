from io import BytesIO
from pathlib import Path

import pytest
from fastapi import HTTPException, UploadFile
from pypdf import PdfWriter
from starlette.datastructures import Headers

from app.core.config import settings
from app.services.resume_service import analyze_resume, resolve_safe_resume_path, validate_resume_upload


def _build_valid_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


MINIMAL_PDF = _build_valid_pdf_bytes()


def test_validate_resume_rejects_bad_extension_mime_magic_and_size():
    with pytest.raises(HTTPException) as exc_ext:
        validate_resume_upload("resume.exe", "application/pdf", MINIMAL_PDF)
    assert exc_ext.value.status_code == 400

    with pytest.raises(HTTPException) as exc_mime:
        validate_resume_upload("resume.pdf", "text/plain", MINIMAL_PDF)
    assert exc_mime.value.status_code == 400

    with pytest.raises(HTTPException) as exc_magic:
        validate_resume_upload("resume.pdf", "application/pdf", b"NOT_A_PDF_DATA")
    assert exc_magic.value.status_code == 400

    with pytest.raises(HTTPException) as exc_empty:
        validate_resume_upload("resume.pdf", "application/pdf", b"")
    assert exc_empty.value.status_code == 400

    oversized = b"%PDF-" + (b"x" * settings.MAX_RESUME_SIZE_BYTES)
    with pytest.raises(HTTPException) as exc_size:
        validate_resume_upload("resume.pdf", "application/pdf", oversized)
    assert exc_size.value.status_code == 413


def test_resolve_safe_resume_path_blocks_traversal(tmp_path: Path):
    with pytest.raises(HTTPException) as exc:
        resolve_safe_resume_path(tmp_path, "../../outside.pdf")
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_analyze_resume_uses_server_generated_uuid_filename(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(settings, "RESUME_STORAGE_DIR", str(tmp_path))
    upload = UploadFile(
        file=BytesIO(MINIMAL_PDF),
        filename="../../malicious_name.pdf",
        headers=Headers({"content-type": "application/pdf"}),
    )
    result = await analyze_resume("Test Candidate", upload)
    saved_name = result["file_name"]
    assert ".." not in saved_name
    assert "/" not in saved_name
    assert "\\" not in saved_name
    assert saved_name.endswith(".pdf")
    assert (tmp_path / saved_name).exists()
