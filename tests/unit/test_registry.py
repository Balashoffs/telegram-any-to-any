from pathlib import Path

import pytest

from app.converters.base import ConversionResult, Converter, Source
from app.converters.registry import (
    FILE_EXT_TO_KIND,
    detect_input_kind_from_document,
    detect_input_kind_from_text,
    get,
    outputs_for,
    register,
)
from app.util.errors import UnsupportedConversion


class _StubConverter(Converter):
    def __init__(self, input_kind: str, output_format: str, display: str = "Stub") -> None:
        self.input_kind = input_kind
        self.output_format = output_format
        self.display_name = display

    async def convert(self, source: Source) -> ConversionResult:
        return ConversionResult(
            artifact_path=Path("/tmp/x"), suggested_name="x", mime_type="text/plain"
        )


@pytest.fixture(autouse=True)
def _clean_registry():
    """Save-and-restore the registry around each test so tests that register
    stubs don't pollute the real UrlToMdConverter registration used elsewhere."""
    from app.converters.registry import _CONVERTERS as C
    from app.converters.registry import FILE_EXT_TO_KIND as F
    saved_c, saved_f = dict(C), dict(F)
    C.clear(); F.clear()
    yield
    C.clear(); F.clear()
    C.update(saved_c); F.update(saved_f)


def test_register_and_get() -> None:
    c = _StubConverter("url", "md")
    register(c)
    assert get("url", "md") is c


def test_get_raises_for_missing_pair() -> None:
    with pytest.raises(UnsupportedConversion):
        get("url", "pdf")


def test_duplicate_registration_raises() -> None:
    register(_StubConverter("url", "md"))
    with pytest.raises(ValueError):
        register(_StubConverter("url", "md"))


def test_outputs_for_returns_all_converters_matching_input_kind() -> None:
    a = _StubConverter("url", "md", "MD")
    b = _StubConverter("url", "txt", "TXT")
    c = _StubConverter("pdf_file", "md", "PDF-MD")
    register(a); register(b); register(c)
    result = outputs_for("url")
    assert set(result) == {a, b}


def test_outputs_for_returns_empty_list_when_no_match() -> None:
    assert outputs_for("docx_file") == []


def test_detect_url_from_text() -> None:
    assert detect_input_kind_from_text("https://example.com/x") == "url"
    assert detect_input_kind_from_text("  http://a.b/c  ") == "url"
    assert detect_input_kind_from_text("not a url") is None
    assert detect_input_kind_from_text("see https://a.b — it's cool") is None


def test_detect_document_kind() -> None:
    FILE_EXT_TO_KIND["pdf"] = "pdf_file"
    try:
        assert detect_input_kind_from_document("paper.pdf") == "pdf_file"
        assert detect_input_kind_from_document("paper.PDF") == "pdf_file"
        assert detect_input_kind_from_document("unknown.xyz") is None
        assert detect_input_kind_from_document("") is None
    finally:
        FILE_EXT_TO_KIND.pop("pdf", None)
