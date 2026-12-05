"""
Tests for Excel (.xlsx) file support.

Unit tests run without any external service.
Integration tests require a running docling-serve instance.

To run all tests:
    uv run pytest tests/test_excel.py

To run only unit tests:
    uv run pytest tests/test_excel.py -m "not integration"

To run integration tests:
    PAPERLESS_DOCLING_SERVE_URL=http://localhost:5000 uv run pytest tests/test_excel.py -m integration
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from docling_core.types.doc.document import DoclingDocument

from pgx_docling_serve.parsers import DoclingRemoteParser
from pgx_docling_serve.serve import DoclingRemoteConverter


XLSX_MIME_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture
def sample_xlsx():
    """Get the path to the sample Excel file."""
    xlsx_path = Path(__file__).parent / "sample.xlsx"

    if not xlsx_path.exists():
        pytest.skip(f"Sample xlsx not found at {xlsx_path}")

    return xlsx_path


@pytest.fixture
def converter():
    """Create a DoclingRemoteConverter instance."""
    return DoclingRemoteConverter()


class TestExcelMimeTypeSupport:
    """Unit tests for Excel MIME type registration — no server required."""

    def test_xlsx_in_supported_mime_types(self):
        """DoclingRemoteParser must advertise xlsx support."""
        supported = DoclingRemoteParser.supported_mime_types()
        assert XLSX_MIME_TYPE in supported

    def test_xlsx_mime_type_maps_to_correct_extension(self):
        """The xlsx MIME type must map to the .xlsx extension."""
        supported = DoclingRemoteParser.supported_mime_types()
        assert supported[XLSX_MIME_TYPE] == ".xlsx"

    def test_pdf_still_supported_alongside_xlsx(self):
        """Adding xlsx support must not drop PDF support."""
        supported = DoclingRemoteParser.supported_mime_types()
        assert "application/pdf" in supported

    def test_score_returns_100_for_xlsx(self, sample_xlsx):
        """Parser score must be 100 for xlsx files."""
        score = DoclingRemoteParser.score(XLSX_MIME_TYPE, sample_xlsx.name, sample_xlsx)
        assert score == 100


class TestExcelConverter:
    """Unit tests for DoclingRemoteConverter with xlsx — no server required."""

    def test_converter_initializes(self, converter):
        """Converter should initialise without errors."""
        assert converter is not None
        assert converter.base_url is not None

    def test_convert_dispatches_xlsx_via_easyocr_path(self, converter, sample_xlsx):
        """convert() should call convert_easyocr for the default mode."""
        mock_doc = MagicMock(spec=DoclingDocument)
        with patch.object(converter, "convert_easyocr", return_value=mock_doc) as mock_method:
            result = converter.convert(sample_xlsx)

        mock_method.assert_called_once_with(sample_xlsx)
        assert result is mock_doc

    def test_convert_easyocr_calls_internal_convert(self, converter, sample_xlsx):
        """convert_easyocr() must delegate to _convert() with an easyocr options object."""
        mock_doc = MagicMock(spec=DoclingDocument)
        with patch.object(converter, "_convert", return_value=mock_doc) as mock_internal:
            result = converter.convert_easyocr(sample_xlsx)

        mock_internal.assert_called_once()
        call_args = mock_internal.call_args
        assert call_args[0][0] == sample_xlsx
        options = call_args[0][1]
        assert options.ocr_preset == "easyocr"
        assert result is mock_doc

    def test_convert_tesseract_calls_internal_convert(self, converter, sample_xlsx):
        """convert_tesseract() must delegate to _convert() with a tesseract options object."""
        mock_doc = MagicMock(spec=DoclingDocument)
        with patch.object(converter, "_convert", return_value=mock_doc) as mock_internal:
            result = converter.convert_tesseract(sample_xlsx)

        mock_internal.assert_called_once()
        call_args = mock_internal.call_args
        assert call_args[0][0] == sample_xlsx
        options = call_args[0][1]
        assert options.ocr_preset == "tesseract"
        assert result is mock_doc


class TestExcelIntegration:
    """Integration tests that require a running docling-serve instance."""

    @pytest.mark.integration
    def test_xlsx_conversion_returns_docling_document(self, converter, sample_xlsx):
        """Full conversion of an xlsx file must return a valid DoclingDocument."""
        result = converter.convert(sample_xlsx)

        assert isinstance(result, DoclingDocument)
        assert result.name is not None
        print(f"\nDocument name: {result.name}")

    @pytest.mark.integration
    def test_xlsx_conversion_contains_table_content(self, converter, sample_xlsx):
        """Converted xlsx document should contain table data from the spreadsheet."""
        result = converter.convert(sample_xlsx)

        assert isinstance(result, DoclingDocument)
        markdown = result.export_to_markdown()
        assert len(markdown) > 0
        # sample.xlsx has rows labelled "Row 1" … "Row 6"
        assert "Row 1" in markdown
        print(f"\nMarkdown output ({len(markdown)} chars):\n{markdown[:500]}")

    @pytest.mark.integration
    def test_parser_parse_xlsx(self, sample_xlsx):
        """DoclingRemoteParser.parse() must populate get_text() for an xlsx file."""
        with DoclingRemoteParser() as parser:
            parser.parse(sample_xlsx, XLSX_MIME_TYPE)
            text = parser.get_text()

        assert text is not None
        assert len(text) > 0
        print(f"\nParser text output ({len(text)} chars):\n{text[:500]}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
