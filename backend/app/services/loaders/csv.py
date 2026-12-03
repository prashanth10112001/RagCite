import csv
from io import StringIO

from app.services.loaders.base import (
    BaseLoader,
    DocumentSection,
)


class CSVLoader(BaseLoader):
    def load(self, content: bytes) -> list[DocumentSection]:
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(StringIO(text))

        if not reader.fieldnames:
            raise ValueError("CSV has no headers")

        sections = []

        for index, row in enumerate(reader, start=2):
            if None in row:
                raise ValueError("Invalid CSV row structure")

            values = [f"{key}: {value}" for key, value in row.items() if value]

            row_text = " | ".join(values)

            if row_text:
                sections.append(
                    DocumentSection(
                        text=row_text,
                        metadata={
                            "row": index,
                        },
                    )
                )

        return sections
