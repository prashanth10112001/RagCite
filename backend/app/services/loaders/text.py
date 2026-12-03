from app.services.loaders.base import (
    BaseLoader,
    DocumentSection,
)


class TextLoader(BaseLoader):
    def load(self, content: bytes) -> list[DocumentSection]:
        lines = content.decode("utf-8-sig").splitlines()
        sections = []

        block_size = 20

        for start in range(0, len(lines), block_size):
            block = lines[start : start + block_size]
            text = "\n".join(block).strip()

            if text:
                sections.append(
                    DocumentSection(
                        text=text,
                        metadata={
                            "line_start": start + 1,
                            "line_end": start + len(block),
                        },
                    )
                )

        return sections
