import asyncio
import hashlib
from io import BytesIO
from zipfile import ZipFile

import pytest
from fastapi import HTTPException, UploadFile

from app.core.config import settings
from app.services.file_validation import validate_upload
from tests.fixtures import make_docx, make_pdf


def validate(filename, content):
    async def run():
        upload = UploadFile(
            filename=filename,
            file=BytesIO(content),
        )

        try:
            return await validate_upload(upload)
        finally:
            await upload.close()

    return asyncio.run(run())


@pytest.mark.parametrize(
    ("filename", "content"),
    [
        ("sample.txt", b"PostgreSQL database"),
        ("sample.md", b"# Introduction\nMarkdown content"),
        ("sample.csv", b"name,code\nIndia,IN"),
        ("sample.pdf", make_pdf("PDF content")),
        ("sample.docx", make_docx("Word content")),
    ],
)
def test_supported_formats(filename, content):
    name, extension, data, digest = validate(
        filename,
        content,
    )

    assert name == filename
    assert extension == "." + filename.split(".")[-1]
    assert data == content
    assert digest == hashlib.sha256(content).hexdigest()


def test_filename_sanitization():
    name, _, _, _ = validate(
        r"..\private\sample.txt",
        b"Valid content",
    )

    assert name == "sample.txt"


def test_uppercase_extension():
    _, extension, _, _ = validate(
        "sample.TXT",
        b"Valid content",
    )

    assert extension == ".txt"


def test_unsupported_extension():
    with pytest.raises(HTTPException) as error:
        validate(
            "sample.exe",
            b"Unsupported content",
        )

    assert error.value.status_code == 415


def test_missing_filename():
    with pytest.raises(HTTPException) as error:
        validate(
            None,
            b"Valid content",
        )

    assert error.value.status_code == 400


def test_long_filename():
    with pytest.raises(HTTPException) as error:
        validate(
            "a" * 256 + ".txt",
            b"Valid content",
        )

    assert error.value.status_code == 400


def test_empty_file():
    with pytest.raises(HTTPException) as error:
        validate("sample.txt", b"")

    assert error.value.status_code == 400


def test_file_size_limit(monkeypatch):
    monkeypatch.setattr(
        settings,
        "max_file_size_mb",
        1,
    )

    content = b"x" * (1024 * 1024 + 1)

    with pytest.raises(HTTPException) as error:
        validate("large.txt", content)

    assert error.value.status_code == 413


def test_invalid_pdf_signature():
    with pytest.raises(HTTPException) as error:
        validate(
            "sample.pdf",
            b"This is not a PDF",
        )

    assert error.value.status_code == 415


def test_invalid_docx_archive():
    with pytest.raises(HTTPException) as error:
        validate(
            "sample.docx",
            b"This is not a ZIP archive",
        )

    assert error.value.status_code == 415


def test_docx_missing_document_xml():
    buffer = BytesIO()

    with ZipFile(buffer, "w") as archive:
        archive.writestr(
            "unrelated.txt",
            "Not a Word document",
        )

    with pytest.raises(HTTPException) as error:
        validate(
            "sample.docx",
            buffer.getvalue(),
        )

    assert error.value.status_code == 415


def test_invalid_utf8():
    with pytest.raises(HTTPException) as error:
        validate(
            "sample.txt",
            b"\xff\xfe\xff",
        )

    assert error.value.status_code == 415


def test_binary_null_character():
    with pytest.raises(HTTPException) as error:
        validate(
            "sample.txt",
            b"hello\x00world",
        )

    assert error.value.status_code == 415


def test_utf8_bom_is_accepted():
    content = b"\xef\xbb\xbfValid text"

    _, _, data, _ = validate(
        "sample.txt",
        content,
    )

    assert data == content


def test_hash_is_content_based():
    first = validate(
        "first.txt",
        b"Same content",
    )

    second = validate(
        "second.txt",
        b"Same content",
    )

    assert first[3] == second[3]
