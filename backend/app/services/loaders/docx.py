from io import BytesIO

from docx import Document

from app.services.loaders.base import (
    BaseLoader,
    DocumentSection,
)


class DOCXLoader(BaseLoader):
    def load(self, content: bytes) -> list[DocumentSection]:
        document = Document(BytesIO(content))
        sections = []

        for index, paragraph in enumerate(document.paragraphs, start=1):
            text = paragraph.text.strip()

            if text:
                sections.append(
                    DocumentSection(
                        text=text,
                        metadata={
                            "paragraph": index,
                        },
                    )
                )

        return sections
