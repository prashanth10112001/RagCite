from dataclasses import dataclass

from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
)

from app.core.config import settings
from app.services.loaders.base import DocumentSection


@dataclass
class TextChunk:
    content: str
    chunk_index: int
    source_metadata: dict


splitter = RecursiveCharacterTextSplitter(
    chunk_size=settings.chunk_size,
    chunk_overlap=settings.chunk_overlap,
    separators=["\n\n", "\n", " ", ""],
    length_function=len,
)


def create_chunks(
    sections: list[DocumentSection],
) -> list[TextChunk]:

    chunks = []

    for section in sections:
        texts = splitter.split_text(section.text)

        for text in texts:
            text = text.strip()

            if not text:
                continue

            chunks.append(
                TextChunk(
                    content=text,
                    chunk_index=len(chunks),
                    source_metadata=dict(section.metadata),
                )
            )

            if len(chunks) > settings.max_chunks_per_document:
                raise ValueError("Document exceeds maximum chunk limit")

    return chunks
