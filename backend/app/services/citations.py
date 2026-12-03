import re
from dataclasses import dataclass

from app.schemas.chat import Citation
from app.services.prompts import REFUSAL_MESSAGE


CITATION_PATTERN = re.compile(r"\[(\d{1,6})\]")


@dataclass
class CitationValidation:
    answer: str
    sources: list[Citation]

    valid_citations: set[int]
    invalid_citations: set[int]

    citation_valid: bool
    refused: bool


def validate_citations(
    answer: str,
    sources: list[Citation],
) -> CitationValidation:

    if answer.strip() == REFUSAL_MESSAGE:
        return CitationValidation(
            answer=REFUSAL_MESSAGE,
            sources=[],
            valid_citations=set(),
            invalid_citations=set(),
            citation_valid=True,
            refused=True,
        )

    source_map = {source.index: source for source in sources}

    cited = {int(match) for match in CITATION_PATTERN.findall(answer)}

    valid = cited.intersection(source_map)
    invalid = cited.difference(source_map)

    def replace_invalid(match):
        index = int(match.group(1))

        if index in source_map:
            return match.group(0)

        return ""

    cleaned_answer = CITATION_PATTERN.sub(
        replace_invalid,
        answer,
    ).strip()

    if not valid:
        return CitationValidation(
            answer=REFUSAL_MESSAGE,
            sources=[],
            valid_citations=set(),
            invalid_citations=invalid,
            citation_valid=False,
            refused=True,
        )

    used_sources = [source_map[index] for index in sorted(valid)]

    return CitationValidation(
        answer=cleaned_answer,
        sources=used_sources,
        valid_citations=valid,
        invalid_citations=invalid,
        citation_valid=not invalid,
        refused=False,
    )
