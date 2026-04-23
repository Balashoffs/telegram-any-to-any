from typing import Literal

FetchKind = Literal["dns", "http", "timeout", "network"]
_VALID_FETCH_KINDS: frozenset[str] = frozenset({"dns", "http", "timeout", "network"})


class ConversionError(Exception):
    """Base class for all conversion-path failures."""


class InvalidUrl(ConversionError):
    """URL is malformed or has an unsupported scheme."""


class BlockedUrl(ConversionError):
    """URL resolves to a non-public address and was blocked by SSRF guard."""


class FetchFailed(ConversionError):
    def __init__(self, kind: FetchKind, status: int | None = None) -> None:
        if kind not in _VALID_FETCH_KINDS:
            raise ValueError(f"FetchFailed kind must be one of {_VALID_FETCH_KINDS}, got {kind!r}")
        self.kind: FetchKind = kind
        self.status: int | None = status
        super().__init__(f"FetchFailed(kind={kind}, status={status})")


class ResponseTooLarge(ConversionError):
    """HTTP response body exceeded the configured size cap."""


class NoContentExtracted(ConversionError):
    """trafilatura could not extract main content from the page."""


class UploadFailed(ConversionError):
    """Telegram rejected the artifact upload."""


class UnsupportedConversion(ConversionError):
    """No converter registered for the requested (input_kind, output_format) pair."""

    def __init__(self, input_kind: str, output_format: str) -> None:
        self.input_kind = input_kind
        self.output_format = output_format
        super().__init__(f"No converter for {input_kind!r} -> {output_format!r}")
