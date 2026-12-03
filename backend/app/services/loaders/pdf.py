import pymupdf

from app.services.loaders.base import (
    BaseLoader,
    DocumentSection,
)


class PDFLoader(BaseLoader):
    def load(self, content: bytes) -> list[DocumentSection]:
        sections = []

        with pymupdf.open(
            stream=content,
            filetype="pdf",
        ) as document:
            if document.needs_pass:
                raise ValueError("Encrypted PDFs are unsupported")

            for page_number, page in enumerate(document, start=1):
                text = page.get_text().strip()

                if text:
                    sections.append(
                        DocumentSection(
                            text=text,
                            metadata={
                                "page": page_number,
                            },
                        )
                    )

        return sections
