from io import BytesIO

import pymupdf
from docx import Document


def make_pdf(*pages: str) -> bytes:
    with pymupdf.open() as document:
        for text in pages:
            page = document.new_page()

            if text:
                page.insert_text(
                    (72, 72),
                    text,
                    fontsize=12,
                )

        return document.tobytes()


def make_docx(*paragraphs: str) -> bytes:
    document = Document()

    for text in paragraphs:
        document.add_paragraph(text)

    buffer = BytesIO()
    document.save(buffer)

    return buffer.getvalue()


def deterministic_embedding(
    text: str,
) -> list[float]:
    normalized = text.casefold()

    vector = [0.0] * 768

    if "postgresql" in normalized:
        vector[0] = 1.0

    elif "authentication" in normalized:
        vector[1] = 1.0

    elif "python" in normalized:
        vector[2] = 1.0

    else:
        vector[3] = 1.0

    return vector
