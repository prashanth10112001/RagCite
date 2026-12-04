import re
import statistics
import unicodedata


def normalize(text: str) -> str:
    text = unicodedata.normalize(
        "NFKC",
        text,
    ).casefold()

    return " ".join(text.split())


def matches_evidence(result, evidence):
    if result["filename"] != evidence["filename"]:
        return False

    return normalize(evidence["text"]) in normalize(result["content"])


def is_relevant(result, evidence):
    return any(matches_evidence(result, item) for item in evidence)


def hit_rate_at_k(results, evidence, k):
    return int(any(is_relevant(result, evidence) for result in results[:k]))


def reciprocal_rank(results, evidence, k=5):
    for rank, result in enumerate(
        results[:k],
        start=1,
    ):
        if is_relevant(result, evidence):
            return 1 / rank

    return 0.0


def evidence_coverage_at_k(results, evidence, k=5):
    if not evidence:
        return None

    matched = sum(
        any(matches_evidence(result, item) for result in results[:k])
        for item in evidence
    )

    return matched / len(evidence)


def percentile(values, percent):
    if not values:
        return None

    if len(values) == 1:
        return round(values[0], 2)

    ordered = sorted(values)

    position = (len(ordered) - 1) * percent / 100

    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)

    fraction = position - lower

    result = ordered[lower] + fraction * (ordered[upper] - ordered[lower])

    return round(result, 2)


def mean(values):
    values = [value for value in values if value is not None]

    if not values:
        return None

    return round(
        statistics.mean(values),
        4,
    )


def citation_indices(answer):

    indices = set()

    groups = re.findall(
        r"\[([0-9,\s\-–]+)\]",
        answer,
    )

    for group in groups:
        for item in group.split(","):
            match = re.fullmatch(
                r"(\d{1,6})(?:\s*[-–]\s*(\d{1,6}))?",
                item.strip(),
            )

            if match is None:
                return None

            start = int(match.group(1))

            end = int(match.group(2)) if match.group(2) is not None else start

            if start > end or end - start + 1 > 20:
                return None

            indices.update(range(start, end + 1))

    return indices


def citations_resolve(answer, sources):

    cited = citation_indices(answer)

    available = {source["index"] for source in sources}

    return bool(cited) and cited == available
