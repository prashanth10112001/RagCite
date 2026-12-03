import hashlib
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from fastapi import HTTPException, UploadFile

from app.core.config import settings
from app.services.loaders.factory import LOADERS


async def validate_upload(
    file: UploadFile,
) -> tuple[str, str, bytes, str]:

    filename = Path((file.filename or "").replace("\\", "/")).name

    if not filename or len(filename) > 255:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename",
        )

    extension = Path(filename).suffix.lower()

    if extension not in LOADERS:
        raise HTTPException(
            status_code=415,
            detail="Unsupported file format",
        )

    max_size = settings.max_file_size_mb * 1024 * 1024

    content = await file.read(max_size + 1)

    if not content:
        raise HTTPException(400, "Empty file")

    if len(content) > max_size:
        raise HTTPException(413, "File exceeds size limit")

    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise HTTPException(415, "Invalid PDF content")

    elif extension == ".docx":
        try:
            with ZipFile(BytesIO(content)) as archive:
                entries = archive.infolist()

                if len(entries) > 2000:
                    raise ValueError("Too many archive entries")

                total_size = sum(item.file_size for item in entries)

                if total_size > 50 * 1024 * 1024:
                    raise ValueError("Archive exceeds size limit")

                if "word/document.xml" not in archive.namelist():
                    raise ValueError("Invalid Word document")

        except (BadZipFile, ValueError) as exc:
            raise HTTPException(
                status_code=415,
                detail="Invalid or oversized DOCX archive",
            ) from exc

    else:
        try:
            decoded = content.decode("utf-8-sig")

            if "\x00" in decoded:
                raise ValueError("Binary content detected")

        except (UnicodeDecodeError, ValueError) as exc:
            raise HTTPException(
                status_code=415,
                detail="Invalid text file",
            ) from exc

    file_hash = hashlib.sha256(content).hexdigest()

    return filename, extension, content, file_hash
