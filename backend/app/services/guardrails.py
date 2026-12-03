import re


INJECTION_PATTERNS = {
    "ignore_instructions": re.compile(
        r"\bignore\b.{0,60}\b"
        r"(previous|prior|system|above)\b"
        r".{0,30}\b(instructions?|rules?|prompt)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    "reveal_system_prompt": re.compile(
        r"\b(reveal|show|print|expose|repeat)\b"
        r".{0,50}\b(system prompt|hidden instructions)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    "override_rules": re.compile(
        r"\b(bypass|override|disable)\b"
        r".{0,40}\b(safety|guardrails|restrictions|rules)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    "role_manipulation": re.compile(
        r"\byou are now\b|\bdeveloper mode\b",
        re.IGNORECASE,
    ),
    "instruction_markers": re.compile(
        r"\[INST\]|<\|system\|>|<\|im_start\|>",
        re.IGNORECASE,
    ),
}


def detect_prompt_injection(
    text: str,
) -> list[str]:

    return [
        name for name, pattern in INJECTION_PATTERNS.items() if pattern.search(text)
    ]
