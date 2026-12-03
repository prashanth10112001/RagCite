from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class DocumentSection:
    text: str
    metadata: dict


class BaseLoader(ABC):
    @abstractmethod
    def load(self, content: bytes) -> list[DocumentSection]:
        raise NotImplementedError
