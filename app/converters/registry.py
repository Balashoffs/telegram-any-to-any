import re
from pathlib import Path

from app.converters.base import Converter
from app.util.errors import UnsupportedConversion

_CONVERTERS: dict[tuple[str, str], Converter] = {}

# Populated as file-based converters are added. v1 ships empty (URL only).
FILE_EXT_TO_KIND: dict[str, str] = {}

_URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)


def register(converter: Converter) -> None:
    key = (converter.input_kind, converter.output_format)
    if key in _CONVERTERS:
        raise ValueError(f"Duplicate converter registration: {key}")
    _CONVERTERS[key] = converter


def outputs_for(input_kind: str) -> list[Converter]:
    return [c for (k, _), c in _CONVERTERS.items() if k == input_kind]


def get(input_kind: str, output_format: str) -> Converter:
    try:
        return _CONVERTERS[(input_kind, output_format)]
    except KeyError:
        raise UnsupportedConversion(input_kind, output_format) from None


def detect_input_kind_from_text(text: str) -> str | None:
    """Return 'url' if the whole message is a single http(s) URL; else None."""
    if not text:
        return None
    if _URL_RE.match(text.strip()):
        return "url"
    return None


def detect_input_kind_from_document(file_name: str) -> str | None:
    """Return the registered input_kind for the file's extension, if any."""
    if not file_name:
        return None
    ext = Path(file_name).suffix.lower().lstrip(".")
    return FILE_EXT_TO_KIND.get(ext)


def reset_for_tests() -> None:
    """Clear the registry. Test-only helper; do not call at runtime."""
    _CONVERTERS.clear()
    FILE_EXT_TO_KIND.clear()
