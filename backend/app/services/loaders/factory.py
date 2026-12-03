from app.services.loaders.base import BaseLoader
from app.services.loaders.pdf import PDFLoader
from app.services.loaders.docx import DOCXLoader
from app.services.loaders.text import TextLoader
from app.services.loaders.markdown import MarkdownLoader
from app.services.loaders.csv import CSVLoader


LOADERS = {
    ".pdf": PDFLoader,
    ".docx": DOCXLoader,
    ".txt": TextLoader,
    ".md": MarkdownLoader,
    ".csv": CSVLoader,
}


def get_loader(extension: str) -> BaseLoader:
    loader_class = LOADERS.get(extension.lower())

    if loader_class is None:
        raise ValueError(f"Unsupported file format: {extension}")

    return loader_class()
