import re
from dataclasses import dataclass

from app.schemas.chat import Citation
from app.services.prompts import REFUSAL_MESSAGE


CITATION_PATTERN = re.compile(r"\[([0-9,\s\-–]+)\]")

CITATION_ITEM_PATTERN = re.compile(r"(\d{1,6})(?:\s*[-–]\s*(\d{1,6}))?")

MAX_CITATION_RANGE = 20


@dataclass
class CitationValidation:
    answer: str
    sources: list[Citation]

    valid_citations: set[int]
    invalid_citations: set[int]

    citation_valid: bool
    refused: bool


def parse_citation_group(
    group: str,
) -> list[int] | None:

    indices = []

    for item in group.split(","):
        match = CITATION_ITEM_PATTERN.fullmatch(item.strip())

        if match is None:
            return None

        start = int(match.group(1))
        end = int(match.group(2)) if match.group(2) is not None else start

        if start > end or end - start + 1 > MAX_CITATION_RANGE:
            return None

        indices.extend(range(start, end + 1))

    return list(dict.fromkeys(indices))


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

    valid: set[int] = set()
    invalid: set[int] = set()

    malformed = False

    def replace_group(match: re.Match) -> str:
        nonlocal malformed

        indices = parse_citation_group(match.group(1))

        if indices is None:
            malformed = True
            return ""

        resolved = []

        for index in indices:
            if index in source_map:
                valid.add(index)
                resolved.append(f"[{index}]")

            else:
                invalid.add(index)

        return "".join(resolved)

    cleaned_answer = CITATION_PATTERN.sub(
        replace_group,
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
        citation_valid=(not invalid and not malformed),
        refused=False,
    )
