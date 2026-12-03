from app.core.config import settings
from app.services.chunking import create_chunks
from app.services.loaders.base import DocumentSection


def test_chunking_preserves_metadata():
    sections = [
        DocumentSection(
            text="Database indexing improves retrieval. " * 100,
            metadata={"page": 3},
        )
    ]

    chunks = create_chunks(sections)

    assert len(chunks) > 1

    for index, chunk in enumerate(chunks):
        assert chunk.content
        assert len(chunk.content) <= settings.chunk_size
        assert chunk.chunk_index == index
        assert chunk.source_metadata["page"] == 3


def test_empty_content():
    sections = [
        DocumentSection(
            text="   ",
            metadata={"page": 1},
        )
    ]

    assert create_chunks(sections) == []
