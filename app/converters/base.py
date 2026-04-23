from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Source:
    """Input to a converter. Exactly one of `url` or `file_path` is populated."""
    url: str | None = None
    file_path: Path | None = None
    tg_file_id: str | None = None


@dataclass(frozen=True)
class ConversionResult:
    """Output of a converter — a single artifact ready for Telegram upload."""
    artifact_path: Path
    suggested_name: str
    mime_type: str


class Converter(ABC):
    input_kind: str
    output_format: str
    display_name: str

    @abstractmethod
    async def convert(self, source: Source) -> ConversionResult: ...
