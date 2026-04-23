import pytest

from app.util.errors import (
    BlockedUrl,
    ConversionError,
    FetchFailed,
    InvalidUrl,
    NoContentExtracted,
    ResponseTooLarge,
    UnsupportedConversion,
    UploadFailed,
)


def test_all_errors_inherit_from_conversion_error() -> None:
    for exc_class in [
        InvalidUrl, BlockedUrl, ResponseTooLarge,
        NoContentExtracted, UploadFailed, UnsupportedConversion,
    ]:
        assert issubclass(exc_class, ConversionError)
    assert issubclass(FetchFailed, ConversionError)


def test_fetch_failed_carries_kind_and_status() -> None:
    err = FetchFailed(kind="http", status=404)
    assert err.kind == "http"
    assert err.status == 404


def test_fetch_failed_allows_no_status() -> None:
    err = FetchFailed(kind="timeout")
    assert err.kind == "timeout"
    assert err.status is None


def test_fetch_failed_rejects_unknown_kind() -> None:
    with pytest.raises(ValueError):
        FetchFailed(kind="potato")  # type: ignore[arg-type]
