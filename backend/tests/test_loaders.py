import pytest

from app.services.loaders.csv import CSVLoader
from app.services.loaders.docx import DOCXLoader
from app.services.loaders.factory import get_loader
from app.services.loaders.markdown import MarkdownLoader
from app.services.loaders.pdf import PDFLoader
from app.services.loaders.text import TextLoader
from tests.fixtures import make_docx, make_pdf


@pytest.mark.parametrize(
    ("extension", "loader_type"),
    [
        (".txt", TextLoader),
        (".md", MarkdownLoader),
        (".csv", CSVLoader),
        (".pdf", PDFLoader),
        (".docx", DOCXLoader),
    ],
)
def test_loader_factory(extension, loader_type):
    assert isinstance(
        get_loader(extension),
        loader_type,
    )


def test_loader_factory_uppercase():
    assert isinstance(
        get_loader(".PDF"),
        PDFLoader,
    )


def test_unsupported_loader():
    with pytest.raises(
        ValueError,
        match="Unsupported file format",
    ):
        get_loader(".exe")


def test_text_loader():
    sections = TextLoader().load(b"First line\nSecond line")

    assert len(sections) == 1

    assert sections[0].text == ("First line\nSecond line")

    assert sections[0].metadata == {
        "line_start": 1,
        "line_end": 2,
    }


def test_text_loader_block_boundaries():
    content = "\n".join(f"Line {index}" for index in range(1, 26)).encode("utf-8")

    sections = TextLoader().load(content)

    assert len(sections) == 2

    assert sections[0].metadata == {
        "line_start": 1,
        "line_end": 20,
    }

    assert sections[1].metadata == {
        "line_start": 21,
        "line_end": 25,
    }


def test_text_loader_blank_content():
    assert TextLoader().load(b" \n\n ") == []


def test_markdown_loader_headings():
    content = (
        b"# Authentication\nVerify user identity.\n## Passwords\nUse strong passwords."
    )

    sections = MarkdownLoader().load(content)

    assert len(sections) == 2

    assert sections[0].metadata == {
        "heading": "Authentication",
        "line_start": 1,
        "line_end": 2,
    }

    assert sections[1].metadata == {
        "heading": "Passwords",
        "line_start": 3,
        "line_end": 4,
    }

    assert "# Authentication" in sections[0].text


def test_markdown_introduction():
    sections = MarkdownLoader().load(b"Introductory text\n# Main\nMain content")

    assert sections[0].metadata["heading"] == ("Introduction")

    assert sections[1].metadata["heading"] == "Main"


def test_markdown_blank_content():
    assert MarkdownLoader().load(b"\n \n") == []


def test_csv_loader():
    content = b"name,code\nIndia,IN\nBrazil,BR"

    sections = CSVLoader().load(content)

    assert len(sections) == 2

    assert sections[0].text == ("name: India | code: IN")

    assert sections[0].metadata == {"row": 2}

    assert sections[1].text == ("name: Brazil | code: BR")

    assert sections[1].metadata == {"row": 3}


def test_csv_without_headers():
    with pytest.raises(
        ValueError,
        match="CSV has no headers",
    ):
        CSVLoader().load(b"")


def test_csv_invalid_row_structure():
    with pytest.raises(
        ValueError,
        match="Invalid CSV row structure",
    ):
        CSVLoader().load(b"name,code\nIndia,IN,extra")


def test_csv_empty_values():
    sections = CSVLoader().load(b"name,code\nIndia,\n,\nBrazil,BR")

    assert len(sections) == 2
    assert sections[0].text == "name: India"
    assert sections[1].metadata["row"] == 4


def test_csv_header_only():
    assert CSVLoader().load(b"name,code\n") == []


def test_docx_loader():
    sections = DOCXLoader().load(
        make_docx(
            "First paragraph",
            "Second paragraph",
        )
    )

    assert len(sections) == 2

    assert sections[0].text == "First paragraph"
    assert sections[0].metadata == {
        "paragraph": 1,
    }

    assert sections[1].metadata == {
        "paragraph": 2,
    }


def test_docx_skips_empty_paragraphs():
    sections = DOCXLoader().load(
        make_docx(
            "First paragraph",
            "",
            "Third paragraph",
        )
    )

    assert len(sections) == 2
    assert sections[1].metadata["paragraph"] == 3


def test_pdf_loader():
    sections = PDFLoader().load(
        make_pdf(
            "First page",
            "Second page",
        )
    )

    assert len(sections) == 2

    assert "First page" in sections[0].text
    assert sections[0].metadata == {"page": 1}

    assert "Second page" in sections[1].text
    assert sections[1].metadata == {"page": 2}


def test_pdf_skips_blank_pages():
    sections = PDFLoader().load(
        make_pdf(
            "First page",
            "",
            "Third page",
        )
    )

    assert len(sections) == 2
    assert sections[1].metadata["page"] == 3


def test_pdf_without_extractable_text():
    sections = PDFLoader().load(make_pdf(""))

    assert sections == []
