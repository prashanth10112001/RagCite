import re

from app.services.loaders.base import (
    BaseLoader,
    DocumentSection,
)


class MarkdownLoader(BaseLoader):
    def load(self, content: bytes) -> list[DocumentSection]:
        lines = content.decode("utf-8-sig").splitlines()

        sections = []
        current_heading = "Introduction"
        current_lines = []
        section_start = 1

        for index, line in enumerate(lines, start=1):
            heading = re.match(r"^#{1,6}\s+(.+)$", line)

            if heading:
                text = "\n".join(current_lines).strip()

                if text:
                    sections.append(
                        DocumentSection(
                            text=text,
                            metadata={
                                "heading": current_heading,
                                "line_start": section_start,
                                "line_end": index - 1,
                            },
                        )
                    )

                current_heading = heading.group(1).strip()
                current_lines = [line]
                section_start = index

            else:
                current_lines.append(line)

        text = "\n".join(current_lines).strip()

        if text:
            sections.append(
                DocumentSection(
                    text=text,
                    metadata={
                        "heading": current_heading,
                        "line_start": section_start,
                        "line_end": len(lines),
                    },
                )
            )

        return sections
